from typing import TYPE_CHECKING, Optional
from sqlalchemy import ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, UUIDMixin, TimestampMixin, TenantScopedMixin

if TYPE_CHECKING:
    from app.models.tenant import Tenant
    from app.models.conversation import Conversation
    from app.models.user import User


class SupportTicket(Base, UUIDMixin, TimestampMixin, TenantScopedMixin):
    __tablename__ = "support_tickets"

    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tenants.id", ondelete="CASCADE"), index=True, nullable=False
    )
    conversation_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("conversations.id", ondelete="SET NULL"), index=True, nullable=True
    )
    customer_email: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    subject: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    priority: Mapped[str] = mapped_column(
        String(20), default="MEDIUM", index=True, nullable=False
    )  # LOW, MEDIUM, HIGH, URGENT
    status: Mapped[str] = mapped_column(
        String(20), default="OPEN", index=True, nullable=False
    )  # OPEN, IN_PROGRESS, RESOLVED, CLOSED
    assigned_to_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True
    )
    escalation_reason: Mapped[str] = mapped_column(String(100), default="LOW_CONFIDENCE", nullable=False)
    agent_notes: Mapped[Optional[str]] = mapped_column(Text, default="", nullable=True)

    tenant: Mapped["Tenant"] = relationship("Tenant", back_populates="tickets")
    conversation: Mapped[Optional["Conversation"]] = relationship("Conversation", back_populates="ticket")
    assigned_agent: Mapped[Optional["User"]] = relationship("User", back_populates="assigned_tickets")

    __table_args__ = (
        Index("ix_tickets_tenant_status_created", "tenant_id", "status", "created_at"),
    )
