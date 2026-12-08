import math
import uuid
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import RoleChecker, get_current_tenant
from app.core.database import get_db
from app.models.tenant import Tenant
from app.models.user import User
from app.schemas.approval import (
    ApprovalApproveRequest,
    ApprovalCreateRequest,
    ApprovalRejectRequest,
    ApprovalRequestResponse,
)
from app.schemas.common import ApiResponse, PaginatedResponse, PaginationMeta
from app.services.approval_service import approval_service

router = APIRouter(prefix="/approvals", tags=["Human-in-the-Loop Approvals"])


@router.get("", response_model=PaginatedResponse[ApprovalRequestResponse])
async def list_approval_requests(
    status: Optional[str] = Query(None, description="PENDING, APPROVED, REJECTED, EXECUTED"),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    current_tenant: Tenant = Depends(get_current_tenant),
    current_user: User = Depends(RoleChecker(["store_owner", "support_agent", "platform_admin"])),
    db: AsyncSession = Depends(get_db),
):
    """List tenant-scoped approval requests."""
    items, total = await approval_service.list_approvals(
        tenant_id=current_tenant.id,
        status_filter=status,
        page=page,
        limit=limit,
        db=db,
    )
    total_pages = max(1, math.ceil(total / limit))
    return PaginatedResponse(
        data=[ApprovalRequestResponse.model_validate(item) for item in items],
        pagination=PaginationMeta(total=total, page=page, limit=limit, total_pages=total_pages),
    )


@router.post("", response_model=ApiResponse[ApprovalRequestResponse])
async def create_approval_request(
    payload: ApprovalCreateRequest,
    current_tenant: Tenant = Depends(get_current_tenant),
    current_user: User = Depends(RoleChecker(["store_owner", "support_agent", "platform_admin"])),
    db: AsyncSession = Depends(get_db),
):
    """Create a pending HITL approval request (idempotent by idempotency_key)."""
    idem_key = payload.idempotency_key or f"manual_{uuid.uuid4().hex}"
    req, created = await approval_service.create_approval_request(
        tenant_id=current_tenant.id,
        requested_action=payload.requested_action,
        idempotency_key=idem_key,
        reason=payload.reason,
        order_number=payload.order_number,
        customer_email=payload.customer_email,
        amount=payload.amount,
        currency=payload.currency,
        conversation_id=payload.conversation_id,
        ticket_id=payload.ticket_id,
        requested_by_agent=f"user:{current_user.email}",
        policy_validation=payload.policy_validation,
        payload=payload.payload,
        db=db,
    )
    msg = "Approval request created." if created else "Existing idempotent approval request returned."
    return ApiResponse(data=ApprovalRequestResponse.model_validate(req), message=msg)


@router.get("/{approval_id}", response_model=ApiResponse[ApprovalRequestResponse])
async def get_approval_request(
    approval_id: str,
    current_tenant: Tenant = Depends(get_current_tenant),
    current_user: User = Depends(RoleChecker(["store_owner", "support_agent", "platform_admin"])),
    db: AsyncSession = Depends(get_db),
):
    """Fetch a single tenant-scoped approval request with full audit trail."""
    req = await approval_service.get_approval(current_tenant.id, approval_id, db)
    return ApiResponse(data=ApprovalRequestResponse.model_validate(req))


@router.post("/{approval_id}/approve", response_model=ApiResponse[ApprovalRequestResponse])
async def approve_and_execute_request(
    approval_id: str,
    payload: ApprovalApproveRequest,
    current_tenant: Tenant = Depends(get_current_tenant),
    current_user: User = Depends(RoleChecker(["store_owner", "platform_admin"])),
    db: AsyncSession = Depends(get_db),
):
    """Authorize and execute a pending sensitive operation."""
    req = await approval_service.approve_and_execute(
        tenant_id=current_tenant.id,
        approval_id=approval_id,
        reviewer=current_user,
        execution_note=payload.execution_note,
        db=db,
    )
    return ApiResponse(
        data=ApprovalRequestResponse.model_validate(req),
        message=f"Approval '{req.requested_action}' executed cleanly.",
    )


@router.post("/{approval_id}/reject", response_model=ApiResponse[ApprovalRequestResponse])
async def reject_request(
    approval_id: str,
    payload: ApprovalRejectRequest,
    current_tenant: Tenant = Depends(get_current_tenant),
    current_user: User = Depends(RoleChecker(["store_owner", "platform_admin"])),
    db: AsyncSession = Depends(get_db),
):
    """Reject a pending approval request with mandatory rejection reason."""
    req = await approval_service.reject_approval(
        tenant_id=current_tenant.id,
        approval_id=approval_id,
        reviewer=current_user,
        rejection_reason=payload.rejection_reason,
        db=db,
    )
    return ApiResponse(
        data=ApprovalRequestResponse.model_validate(req),
        message="Approval request rejected.",
    )
