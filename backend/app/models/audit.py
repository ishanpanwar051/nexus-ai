import json
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base, UUIDMixin

class AuditLog(Base, UUIDMixin):
    __tablename__ = "audit_logs"

    tenant_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("tenants.id", ondelete="SET NULL"), index=True, nullable=True
    )
    user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True
    )
    action: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    resource_type: Mapped[str] = mapped_column(String(50), nullable=False)
    resource_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    _details_json: Mapped[str] = mapped_column("details_json", Text, default="{}", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False, index=True
    )

    @property
    def details(self) -> dict:
        try:
            return json.loads(self._details_json)
        except Exception:
            return {}

    @details.setter
    def details(self, val: dict):
        self._details_json = json.dumps(val or {})


class SecurityEvent(Base, UUIDMixin):
    __tablename__ = "security_events"

    tenant_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("tenants.id", ondelete="SET NULL"), index=True, nullable=True
    )
    event_type: Mapped[str] = mapped_column(
        String(50), index=True, nullable=False
    )  # PROMPT_INJECTION, JAILBREAK, RATE_LIMIT, BOLA_ATTEMPT, PII_LEAK_PREVENTED
    severity: Mapped[str] = mapped_column(
        String(20), default="MEDIUM", index=True, nullable=False
    )  # LOW, MEDIUM, HIGH, CRITICAL
    raw_payload_snippet: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)
    mitigation_taken: Mapped[str] = mapped_column(String(50), default="BLOCKED", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False, index=True
    )
