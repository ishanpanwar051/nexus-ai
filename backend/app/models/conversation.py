import json
from datetime import datetime, timezone
from typing import TYPE_CHECKING, List, Optional
from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, UUIDMixin, TimestampMixin, TenantScopedMixin

if TYPE_CHECKING:
    from app.models.tenant import Tenant
    from app.models.ticket import SupportTicket


class Conversation(Base, UUIDMixin, TimestampMixin, TenantScopedMixin):
    __tablename__ = "conversations"

    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tenants.id", ondelete="CASCADE"), index=True, nullable=False
    )
    customer_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True, index=True)
    customer_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, index=True)
    status: Mapped[str] = mapped_column(
        String(50), default="ACTIVE", index=True, nullable=False
    )  # ACTIVE, RESOLVED, ESCALATED
    channel: Mapped[str] = mapped_column(String(50), default="widget", nullable=False)
    summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    csat_rating: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    tenant: Mapped["Tenant"] = relationship("Tenant", back_populates="conversations")
    messages: Mapped[List["Message"]] = relationship(
        "Message", back_populates="conversation", cascade="all, delete-orphan", order_by="Message.created_at", lazy="selectin"
    )
    ticket: Mapped[Optional["SupportTicket"]] = relationship(
        "SupportTicket", back_populates="conversation", uselist=False
    )

    __table_args__ = (
        Index("ix_conversations_tenant_status_updated", "tenant_id", "status", "updated_at"),
    )


class Message(Base, UUIDMixin, TenantScopedMixin):
    __tablename__ = "messages"

    tenant_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    conversation_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("conversations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False)  # customer, assistant, system, agent
    content: Mapped[str] = mapped_column(Text, nullable=False)
    _citations_json: Mapped[str] = mapped_column("citations_json", Text, default="[]", nullable=False)
    _metadata_json: Mapped[str] = mapped_column("metadata_json", Text, default="{}", nullable=False)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )

    conversation: Mapped["Conversation"] = relationship("Conversation", back_populates="messages")

    __table_args__ = (
        Index("ix_messages_tenant_conv_created", "tenant_id", "conversation_id", "created_at"),
    )

    @property
    def citations(self) -> list:
        try:
            return json.loads(self._citations_json)
        except Exception:
            return []

    @citations.setter
    def citations(self, val: list):
        self._citations_json = json.dumps(val or [])

    @property
    def metadata_dict(self) -> dict:
        try:
            return json.loads(self._metadata_json)
        except Exception:
            return {}

    @metadata_dict.setter
    def metadata_dict(self, val: dict):
        self._metadata_json = json.dumps(val or {})
