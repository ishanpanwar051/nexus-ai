import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import DateTime, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TenantScopedMixin, TimestampMixin, UUIDMixin


class ApprovalRequest(Base, UUIDMixin, TenantScopedMixin, TimestampMixin):
    """Human-in-the-loop approval record for sensitive merchant operations (refunds, cancellations, replacements)."""

    __tablename__ = "approval_requests"

    conversation_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("conversations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    ticket_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("support_tickets.id", ondelete="SET NULL"), nullable=True
    )
    requested_action: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), default="PENDING", nullable=False, index=True)

    order_number: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    customer_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    amount: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    currency: Mapped[str] = mapped_column(String(8), default="USD", nullable=False)
    reason: Mapped[str] = mapped_column(Text, default="", nullable=False)

    _policy_validation_json: Mapped[str] = mapped_column(
        "policy_validation_json", Text, default="{}", nullable=False
    )
    _payload_json: Mapped[str] = mapped_column("payload_json", Text, default="{}", nullable=False)
    _execution_result_json: Mapped[str] = mapped_column(
        "execution_result_json", Text, default="{}", nullable=False
    )
    _audit_trail_json: Mapped[str] = mapped_column(
        "audit_trail_json", Text, default="[]", nullable=False
    )

    requested_by_agent: Mapped[str] = mapped_column(
        String(64), default="return_agent", nullable=False
    )
    reviewed_by_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    executed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)

    __table_args__ = (
        UniqueConstraint("tenant_id", "idempotency_key", name="uq_approval_tenant_idempotency"),
        Index("ix_approvals_tenant_status_created", "tenant_id", "status", "created_at"),
    )

    @property
    def policy_validation(self) -> Dict[str, Any]:
        try:
            return json.loads(self._policy_validation_json or "{}")
        except Exception:
            return {}

    @policy_validation.setter
    def policy_validation(self, val: Dict[str, Any]) -> None:
        self._policy_validation_json = json.dumps(val or {})

    @property
    def payload(self) -> Dict[str, Any]:
        try:
            return json.loads(self._payload_json or "{}")
        except Exception:
            return {}

    @payload.setter
    def payload(self, val: Dict[str, Any]) -> None:
        self._payload_json = json.dumps(val or {})

    @property
    def execution_result(self) -> Dict[str, Any]:
        try:
            return json.loads(self._execution_result_json or "{}")
        except Exception:
            return {}

    @execution_result.setter
    def execution_result(self, val: Dict[str, Any]) -> None:
        self._execution_result_json = json.dumps(val or {})

    @property
    def audit_trail(self) -> List[Dict[str, Any]]:
        try:
            return json.loads(self._audit_trail_json or "[]")
        except Exception:
            return []

    @audit_trail.setter
    def audit_trail(self, val: List[Dict[str, Any]]) -> None:
        self._audit_trail_json = json.dumps(val or [])

    def append_audit_event(self, actor: str, event: str, note: str = "") -> None:
        trail = self.audit_trail
        trail.append(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "actor": actor,
                "event": event,
                "note": note,
            }
        )
        self.audit_trail = trail
