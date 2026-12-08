from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import RoleChecker, get_current_tenant
from app.core.database import get_db
from app.models.audit import SecurityEvent
from app.models.tenant import Tenant
from app.models.user import User
from app.schemas.common import ApiResponse, PaginatedResponse, PaginationMeta
from app.schemas.security import (
    SecurityEventResponse,
    SecurityScanRequest,
    SecurityScanResult,
)
from app.services.security.injection_detector import injection_detector
from app.services.security.rate_limiter import rate_limiter

router = APIRouter(prefix="/security", tags=["Security Guardrails"])


@router.post("/scan", response_model=ApiResponse[SecurityScanResult])
async def scan_text(
    payload: SecurityScanRequest,
    current_tenant: Tenant = Depends(get_current_tenant),
    current_user: User = Depends(RoleChecker(["store_owner", "support_agent", "platform_admin"])),
):
    """Scan text for prompt injections, jailbreaks, obfuscation, and PII (authenticated & rate-limited)."""
    await rate_limiter.check_rate_limit(f"security_scan:{current_tenant.id}", limit=60, window_seconds=60)
    result = injection_detector.scan(payload.text)
    return ApiResponse(data=result, message="Security scan completed.")


@router.get("/events", response_model=PaginatedResponse[SecurityEventResponse])
async def list_security_events(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    current_tenant: Tenant = Depends(get_current_tenant),
    current_user: User = Depends(RoleChecker(["store_owner", "platform_admin"])),
    db: AsyncSession = Depends(get_db),
):
    """View strictly tenant-scoped security threats (unscoped events restricted to platform_admin)."""
    offset = (page - 1) * limit
    if current_user.role == "platform_admin":
        filter_clause = (SecurityEvent.tenant_id == current_tenant.id) | (SecurityEvent.tenant_id.is_(None))
    else:
        filter_clause = SecurityEvent.tenant_id == current_tenant.id

    query = (
        select(SecurityEvent)
        .where(filter_clause)
        .offset(offset)
        .limit(limit)
        .order_by(SecurityEvent.created_at.desc())
    )
    events = list((await db.execute(query)).scalars().all())

    total = (
        await db.execute(select(func.count(SecurityEvent.id)).where(filter_clause))
    ).scalar_one()

    total_pages = (total + limit - 1) // limit if total > 0 else 1
    return PaginatedResponse(
        data=[SecurityEventResponse.model_validate(e) for e in events],
        pagination=PaginationMeta(total=total, page=page, limit=limit, total_pages=total_pages),
    )
