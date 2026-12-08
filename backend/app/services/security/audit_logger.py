from typing import Any, Dict, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.audit import AuditLog, SecurityEvent
from app.services.security.pii_scrubber import pii_scrubber


class AuditLogger:
    @staticmethod
    async def log_security_event(
        db: AsyncSession,
        event_type: str,
        severity: str,
        tenant_id: Optional[str] = None,
        payload_snippet: Optional[str] = None,
        ip_address: Optional[str] = None,
        mitigation: str = "BLOCKED",
    ):
        safe_snippet = (
            pii_scrubber.redact_sensitive_for_logs(payload_snippet)[:500]
            if payload_snippet
            else None
        )
        event = SecurityEvent(
            tenant_id=tenant_id,
            event_type=event_type,
            severity=severity,
            raw_payload_snippet=safe_snippet,
            ip_address=ip_address,
            mitigation_taken=mitigation,
        )
        db.add(event)
        await db.commit()

    @staticmethod
    async def log_action(
        db: AsyncSession,
        action: str,
        resource_type: str,
        tenant_id: Optional[str] = None,
        user_id: Optional[str] = None,
        resource_id: Optional[str] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        log = AuditLog(
            tenant_id=tenant_id,
            user_id=user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        log.details = details or {}
        db.add(log)
        await db.commit()


audit_logger = AuditLogger()
