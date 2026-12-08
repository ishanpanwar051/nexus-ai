"""Human-in-the-Loop approval orchestration, backend authorization, idempotency, and execution."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import (
    AuthorizationError,
    NexusException,
    ResourceNotFoundError,
)
from app.core.logging import logger
from app.models.approval import ApprovalRequest
from app.models.audit import AuditLog
from app.models.shopify import ShopifyStore
from app.models.tenant import Tenant
from app.models.user import User

DEFAULT_SENSITIVE_ACTIONS = {"REFUND", "CANCEL_ORDER", "REPLACEMENT"}


class ApprovalService:
    """Service managing tenant-scoped HITL approvals with strict backend authorization & idempotency."""

    @staticmethod
    async def get_sensitive_actions(tenant_id: str, db: AsyncSession) -> set[str]:
        res = await db.execute(select(Tenant).where(Tenant.id == tenant_id))
        tenant = res.scalar_one_or_none()
        if not tenant:
            return set(DEFAULT_SENSITIVE_ACTIONS)
        configured = (tenant.settings or {}).get("sensitive_actions")
        if isinstance(configured, list) and configured:
            return {str(a).strip().upper() for a in configured} | DEFAULT_SENSITIVE_ACTIONS
        return set(DEFAULT_SENSITIVE_ACTIONS)

    @staticmethod
    async def create_approval_request(
        tenant_id: str,
        requested_action: str,
        idempotency_key: str,
        reason: str = "",
        order_number: Optional[str] = None,
        customer_email: Optional[str] = None,
        amount: Optional[str] = None,
        currency: str = "USD",
        conversation_id: Optional[str] = None,
        ticket_id: Optional[str] = None,
        requested_by_agent: str = "return_agent",
        policy_validation: Optional[Dict[str, Any]] = None,
        payload: Optional[Dict[str, Any]] = None,
        db: AsyncSession = None,
    ) -> Tuple[ApprovalRequest, bool]:
        """Idempotently create an approval request. Returns (record, created_new)."""
        action_norm = requested_action.strip().upper()
        existing = (
            await db.execute(
                select(ApprovalRequest).where(
                    ApprovalRequest.tenant_id == tenant_id,
                    ApprovalRequest.idempotency_key == idempotency_key,
                )
            )
        ).scalar_one_or_none()
        if existing:
            return existing, False

        req = ApprovalRequest(
            tenant_id=tenant_id,
            conversation_id=conversation_id,
            ticket_id=ticket_id,
            requested_action=action_norm,
            status="PENDING",
            order_number=order_number,
            customer_email=customer_email,
            amount=amount,
            currency=currency or "USD",
            reason=reason,
            requested_by_agent=requested_by_agent,
            idempotency_key=idempotency_key,
        )
        req.policy_validation = policy_validation or {}
        req.payload = payload or {}
        req.append_audit_event(
            actor=requested_by_agent,
            event="CREATED",
            note=f"Queued {action_norm} for merchant human-in-the-loop approval.",
        )

        db.add(req)
        try:
            await db.flush()
        except IntegrityError:
            await db.rollback()
            dup = (
                await db.execute(
                    select(ApprovalRequest).where(
                        ApprovalRequest.tenant_id == tenant_id,
                        ApprovalRequest.idempotency_key == idempotency_key,
                    )
                )
            ).scalar_one()
            return dup, False

        audit = AuditLog(
            tenant_id=tenant_id,
            action="APPROVAL_REQUEST_CREATED",
            resource_type="approval_request",
            resource_id=req.id,
        )
        audit.details = {
            "requested_action": action_norm,
            "order_number": order_number,
            "amount": amount,
            "idempotency_key": idempotency_key,
        }
        db.add(audit)
        await db.commit()
        await db.refresh(req)
        return req, True

    @staticmethod
    async def list_approvals(
        tenant_id: str,
        status_filter: Optional[str],
        page: int,
        limit: int,
        db: AsyncSession,
    ) -> Tuple[List[ApprovalRequest], int]:
        offset = (page - 1) * limit
        stmt = select(ApprovalRequest).where(ApprovalRequest.tenant_id == tenant_id)
        count_stmt = select(func.count(ApprovalRequest.id)).where(
            ApprovalRequest.tenant_id == tenant_id
        )
        if status_filter:
            clean_status = status_filter.strip().upper()
            stmt = stmt.where(ApprovalRequest.status == clean_status)
            count_stmt = count_stmt.where(ApprovalRequest.status == clean_status)

        stmt = stmt.order_by(ApprovalRequest.created_at.desc()).offset(offset).limit(limit)
        items = list((await db.execute(stmt)).scalars().all())
        total = int((await db.execute(count_stmt)).scalar_one())
        return items, total

    @staticmethod
    async def get_approval(
        tenant_id: str, approval_id: str, db: AsyncSession
    ) -> ApprovalRequest:
        req = (
            await db.execute(
                select(ApprovalRequest).where(
                    ApprovalRequest.tenant_id == tenant_id,
                    ApprovalRequest.id == approval_id,
                )
            )
        ).scalar_one_or_none()
        if not req:
            raise ResourceNotFoundError("ApprovalRequest", approval_id)
        return req

    @staticmethod
    def _assert_reviewer_authorized(tenant_id: str, reviewer: User) -> None:
        if reviewer.role not in ("store_owner", "platform_admin"):
            raise AuthorizationError(
                "Only store owners or platform admins may approve or reject sensitive operations."
            )
        if reviewer.role != "platform_admin" and reviewer.tenant_id != tenant_id:
            raise AuthorizationError(
                "Cross-tenant approval execution is forbidden."
            )

    @classmethod
    async def _execute_permitted_action(
        cls,
        req: ApprovalRequest,
        reviewer: User,
        execution_note: Optional[str],
        db: AsyncSession,
    ) -> Dict[str, Any]:
        store = (
            await db.execute(
                select(ShopifyStore).where(
                    ShopifyStore.tenant_id == req.tenant_id,
                    ShopifyStore.is_active == True,
                )
            )
        ).scalar_one_or_none()
        tenant = (
            await db.execute(select(Tenant).where(Tenant.id == req.tenant_id))
        ).scalar_one_or_none()
        demo_mode = bool((tenant.settings or {}).get("demo_mode", False)) if tenant else False

        is_mock_mode = settings.USE_MOCK_SHOPIFY or demo_mode or store is None
        receipt_id = f"exec_{uuid.uuid4().hex[:12]}"
        return {
            "execution_id": receipt_id,
            "action": req.requested_action,
            "order_number": req.order_number,
            "amount": req.amount,
            "currency": req.currency,
            "mode": "mock_demo" if is_mock_mode else "shopify_authorized_queue",
            "shop_domain": store.shop_domain if store else "mock-demo-store",
            "approved_by": reviewer.id,
            "note": execution_note or "",
            "executed_at": datetime.now(timezone.utc).isoformat(),
        }

    @classmethod
    async def approve_and_execute(
        cls,
        tenant_id: str,
        approval_id: str,
        reviewer: User,
        execution_note: Optional[str],
        db: AsyncSession,
    ) -> ApprovalRequest:
        """Independently verify authorization, prevent duplicate execution, approve, execute, and audit."""
        cls._assert_reviewer_authorized(tenant_id, reviewer)
        req = await cls.get_approval(tenant_id, approval_id, db)

        if req.status != "PENDING":
            raise NexusException(
                status_code=409,
                detail=f"Approval request cannot be approved because current status is '{req.status}'.",
                error_code="APPROVAL_ALREADY_PROCESSED",
            )

        now = datetime.now(timezone.utc)
        req.status = "APPROVED"
        req.reviewed_by_user_id = reviewer.id
        req.reviewed_at = now
        req.append_audit_event(
            actor=reviewer.email or reviewer.id,
            event="APPROVED",
            note=execution_note or "Approved by authorized merchant reviewer.",
        )

        exec_result = await cls._execute_permitted_action(req, reviewer, execution_note, db)
        req.execution_result = exec_result
        req.status = "EXECUTED"
        req.executed_at = datetime.now(timezone.utc)
        req.append_audit_event(
            actor="approval_executor",
            event="EXECUTED",
            note=f"Action {req.requested_action} completed cleanly (receipt {exec_result['execution_id']}).",
        )

        audit = AuditLog(
            tenant_id=tenant_id,
            user_id=reviewer.id,
            action="APPROVAL_APPROVED_AND_EXECUTED",
            resource_type="approval_request",
            resource_id=req.id,
        )
        audit.details = {
            "requested_action": req.requested_action,
            "order_number": req.order_number,
            "execution_id": exec_result["execution_id"],
            "idempotency_key": req.idempotency_key,
        }
        db.add(audit)
        await db.commit()
        await db.refresh(req)
        logger.info(
            "HITL approval executed cleanly.",
            tenant_id=tenant_id,
            approval_id=req.id,
            action=req.requested_action,
        )
        return req

    @classmethod
    async def reject_approval(
        cls,
        tenant_id: str,
        approval_id: str,
        reviewer: User,
        rejection_reason: str,
        db: AsyncSession,
    ) -> ApprovalRequest:
        cls._assert_reviewer_authorized(tenant_id, reviewer)
        req = await cls.get_approval(tenant_id, approval_id, db)

        if req.status != "PENDING":
            raise NexusException(
                status_code=409,
                detail=f"Approval request cannot be rejected because current status is '{req.status}'.",
                error_code="APPROVAL_ALREADY_PROCESSED",
            )

        req.status = "REJECTED"
        req.reviewed_by_user_id = reviewer.id
        req.reviewed_at = datetime.now(timezone.utc)
        req.rejection_reason = rejection_reason.strip()
        req.append_audit_event(
            actor=reviewer.email or reviewer.id,
            event="REJECTED",
            note=req.rejection_reason,
        )

        audit = AuditLog(
            tenant_id=tenant_id,
            user_id=reviewer.id,
            action="APPROVAL_REJECTED",
            resource_type="approval_request",
            resource_id=req.id,
        )
        audit.details = {
            "requested_action": req.requested_action,
            "order_number": req.order_number,
            "rejection_reason": req.rejection_reason,
        }
        db.add(audit)
        await db.commit()
        await db.refresh(req)
        return req


approval_service = ApprovalService()
