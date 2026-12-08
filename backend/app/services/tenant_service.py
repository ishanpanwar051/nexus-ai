from typing import Optional, Tuple, List
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NexusException, ResourceNotFoundError
from app.core.security import hash_password
from app.models.tenant import Tenant
from app.models.user import User
from app.schemas.tenant import TenantCreate, TenantUpdate


class TenantService:
    @staticmethod
    async def create_tenant(data: TenantCreate, db: AsyncSession) -> Tuple[Tenant, User]:
        # Check if slug exists
        existing_slug = await db.execute(select(Tenant).where(Tenant.slug == data.slug))
        if existing_slug.scalar_one_or_none():
            raise NexusException(
                status_code=400,
                detail=f"Tenant slug '{data.slug}' is already registered.",
                error_code="SLUG_ALREADY_EXISTS",
            )

        # Check if admin email already exists
        existing_user = await db.execute(select(User).where(User.email == data.admin_email))
        if existing_user.scalar_one_or_none():
            raise NexusException(
                status_code=400,
                detail=f"Email '{data.admin_email}' is already registered.",
                error_code="EMAIL_ALREADY_EXISTS",
            )

        # Create Tenant
        tenant = Tenant(
            name=data.name,
            slug=data.slug,
            primary_domain=data.primary_domain,
            plan=data.plan,
            status="active",
        )
        tenant.settings = {
            "brand_color": "#2563EB",
            "bot_name": "Nexus Assistant",
            "welcome_message": f"Hello! How can I help you with {data.name} today?",
            "confidence_threshold": 0.70,
            "auto_escalate_low_confidence": True,
        }
        db.add(tenant)
        await db.flush()

        # Create Store Owner User
        admin_user = User(
            tenant_id=tenant.id,
            email=data.admin_email,
            hashed_password=hash_password(data.admin_password),
            full_name=data.admin_name,
            role="store_owner",
            is_active=True,
            is_verified=True,
        )
        db.add(admin_user)
        await db.commit()
        await db.refresh(tenant)
        await db.refresh(admin_user)

        return tenant, admin_user

    @staticmethod
    async def get_tenant_by_id(tenant_id: str, db: AsyncSession) -> Tenant:
        result = await db.execute(select(Tenant).where(Tenant.id == tenant_id))
        tenant = result.scalar_one_or_none()
        if not tenant:
            raise ResourceNotFoundError("Tenant", tenant_id)
        return tenant

    @staticmethod
    async def get_tenant_by_slug(slug: str, db: AsyncSession) -> Tenant:
        result = await db.execute(select(Tenant).where(Tenant.slug == slug))
        tenant = result.scalar_one_or_none()
        if not tenant:
            raise ResourceNotFoundError("Tenant", slug)
        return tenant

    @staticmethod
    async def update_tenant(tenant_id: str, data: TenantUpdate, db: AsyncSession) -> Tenant:
        tenant = await TenantService.get_tenant_by_id(tenant_id, db)
        if data.name is not None:
            tenant.name = data.name
        if data.primary_domain is not None:
            tenant.primary_domain = data.primary_domain
        if data.plan is not None:
            tenant.plan = data.plan
        if data.status is not None:
            tenant.status = data.status
        if data.settings is not None:
            current_settings = tenant.settings
            current_settings.update(data.settings)
            tenant.settings = current_settings

        await db.commit()
        await db.refresh(tenant)
        return tenant

    @staticmethod
    async def list_tenants(page: int, limit: int, db: AsyncSession) -> Tuple[List[Tenant], int]:
        count_query = select(func.count(Tenant.id))
        total = (await db.execute(count_query)).scalar_one()

        offset = (page - 1) * limit
        query = select(Tenant).offset(offset).limit(limit).order_by(Tenant.created_at.desc())
        result = await db.execute(query)
        tenants = list(result.scalars().all())

        return tenants, total
