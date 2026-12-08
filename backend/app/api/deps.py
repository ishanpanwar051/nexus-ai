from typing import List, Optional
from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
import jwt

from app.core.config import settings
from app.core.database import current_tenant_id, get_db
from app.core.exceptions import (
    AuthenticationError,
    AuthorizationError,
    CrossTenantViolationError,
    TenantNotFoundError,
)
from app.core.logging import correlation_id_ctx, tenant_id_ctx
from app.core.security import decode_token
from app.models.tenant import Tenant
from app.models.user import User
from app.services.rag.demo_seed import ensure_demo_knowledge_seeded

security_bearer = HTTPBearer(auto_error=False)


async def get_correlation_id(
    x_correlation_id: Optional[str] = Header(None, alias="X-Correlation-ID")
) -> str:
    import uuid
    cid = x_correlation_id or str(uuid.uuid4())
    correlation_id_ctx.set(cid)
    return cid


async def get_current_user(
    auth: Optional[HTTPAuthorizationCredentials] = Depends(security_bearer),
    db: AsyncSession = Depends(get_db),
) -> User:
    if not auth or not auth.credentials:
        raise AuthenticationError("Authorization header with Bearer token is required.")

    token = auth.credentials
    try:
        payload = decode_token(token)
    except jwt.ExpiredSignatureError:
        raise AuthenticationError("Token has expired. Please refresh your session.")
    except jwt.InvalidTokenError:
        raise AuthenticationError("Invalid authentication token.")

    user_id = payload.get("sub")
    if not user_id:
        raise AuthenticationError("Token missing subject identifier.")

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise AuthenticationError("User associated with this token no longer exists.")
    if not user.is_active:
        raise AuthenticationError("User account has been disabled.")

    return user


class RoleChecker:
    def __init__(self, allowed_roles: List[str]):
        self.allowed_roles = allowed_roles

    def __call__(self, user: User = Depends(get_current_user)) -> User:
        if user.role not in self.allowed_roles and user.role != "platform_admin":
            raise AuthorizationError(
                f"User role '{user.role}' is not authorized to access this resource."
            )
        return user


async def get_tenant_context(
    request: Request,
    user: Optional[User] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Tenant:
    """Derive tenant access strictly from authenticated user identity.
    Never trusts tenant_id supplied in query or body parameters directly."""
    if not user:
        raise AuthenticationError()

    # Platform Admins may specify an X-Tenant-ID header to manage a tenant
    requested_tenant_id = request.headers.get("X-Tenant-ID")
    target_tenant_id = None

    if user.role == "platform_admin":
        target_tenant_id = requested_tenant_id or user.tenant_id
        if not target_tenant_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Platform admin must specify X-Tenant-ID header to access tenant resources.",
            )
    else:
        if not user.tenant_id:
            raise AuthorizationError("User is not associated with any active tenant.")
        # If client attempted to send conflicting X-Tenant-ID header, reject as cross-tenant violation
        if requested_tenant_id and requested_tenant_id != user.tenant_id:
            raise CrossTenantViolationError("Cannot access tenant resources outside assigned tenant.")
        target_tenant_id = user.tenant_id

    # Verify tenant exists and is active
    result = await db.execute(select(Tenant).where(Tenant.id == target_tenant_id))
    tenant = result.scalar_one_or_none()
    if not tenant:
        raise TenantNotFoundError("Tenant not found or has been removed.")
    if tenant.status == "suspended":
        raise AuthorizationError("Tenant account is currently suspended.")

    # Set thread/task-local context variables
    current_tenant_id.set(tenant.id)
    tenant_id_ctx.set(tenant.id)

    return tenant

# Alias for convenience
get_current_tenant = get_tenant_context


async def get_customer_tenant(
    request: Request,
    auth: Optional[HTTPAuthorizationCredentials] = Depends(security_bearer),
    db: AsyncSession = Depends(get_db),
) -> Tenant:
    """Resolve tenant for customer-facing chat endpoints.
    Allows anonymous web shoppers on the store widget to interact without admin bearer tokens."""
    if auth and auth.credentials:
        try:
            user = await get_current_user(auth=auth, db=db)
            if user:
                return await get_tenant_context(request=request, user=user, db=db)
        except Exception:
            pass

    requested_id = (
        request.headers.get("X-Tenant-ID")
        or request.query_params.get("tenant_id")
        or request.query_params.get("tenant")
    )
    if requested_id:
        result = await db.execute(
            select(Tenant).where(or_(Tenant.id == requested_id, Tenant.slug == requested_id))
        )
        tenant = result.scalar_one_or_none()
        if tenant and tenant.status != "suspended":
            if settings.ENVIRONMENT != "production":
                await ensure_demo_knowledge_seeded(tenant, db)
            current_tenant_id.set(tenant.id)
            tenant_id_ctx.set(tenant.id)
            return tenant
        raise TenantNotFoundError("Requested store tenant was not found or is suspended.")

    # Fallback to the primary active store tenant (auto-provision demo store only outside production)
    result = await db.execute(select(Tenant).where(Tenant.status == "active").order_by(Tenant.created_at.asc()).limit(1))
    tenant = result.scalar_one_or_none()
    if not tenant:
        result = await db.execute(select(Tenant).limit(1))
        tenant = result.scalar_one_or_none()
        if not tenant:
            if settings.ENVIRONMENT == "production":
                raise TenantNotFoundError("No active store tenant configured.")
            tenant = Tenant(
                name="Velocita Bikes",
                slug="store-alpha",
                plan="growth",
                status="active",
                settings={"bot_tone": "friendly_professional"},
            )
            db.add(tenant)
            await db.commit()
            await db.refresh(tenant)

    if settings.ENVIRONMENT != "production":
        await ensure_demo_knowledge_seeded(tenant, db)

    current_tenant_id.set(tenant.id)
    tenant_id_ctx.set(tenant.id)
    return tenant


