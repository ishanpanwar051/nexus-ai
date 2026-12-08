from typing import List
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import RoleChecker, get_current_tenant, get_current_user
from app.core.database import get_db
from app.models.tenant import Tenant
from app.models.user import User
from app.schemas.common import ApiResponse, PaginatedResponse, PaginationMeta
from app.schemas.tenant import TenantCreate, TenantResponse, TenantUpdate
from app.services.tenant_service import TenantService

router = APIRouter(prefix="/tenants", tags=["Tenant Management"])


@router.post("", response_model=ApiResponse[TenantResponse], status_code=status.HTTP_201_CREATED)
async def register_tenant(data: TenantCreate, db: AsyncSession = Depends(get_db)):
    """Register a new e-commerce store tenant along with its initial store owner."""
    tenant, _ = await TenantService.create_tenant(data, db)
    return ApiResponse(
        data=TenantResponse.model_validate(tenant),
        message="Store tenant successfully provisioned.",
    )


@router.get("/current", response_model=ApiResponse[TenantResponse])
async def get_current_store(
    current_tenant: Tenant = Depends(get_current_tenant),
):
    """Retrieve the settings and status of the current authenticated tenant."""
    return ApiResponse(data=TenantResponse.model_validate(current_tenant))


@router.patch("/current", response_model=ApiResponse[TenantResponse])
async def update_current_store(
    data: TenantUpdate,
    current_tenant: Tenant = Depends(get_current_tenant),
    current_user: User = Depends(RoleChecker(["store_owner", "platform_admin"])),
    db: AsyncSession = Depends(get_db),
):
    """Update store settings, bot tone, widget configurations (Store Owner / Admin only)."""
    updated = await TenantService.update_tenant(current_tenant.id, data, db)
    return ApiResponse(data=TenantResponse.model_validate(updated), message="Store settings updated.")


@router.get("", response_model=PaginatedResponse[TenantResponse])
async def list_all_tenants(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(RoleChecker(["platform_admin"])),
    db: AsyncSession = Depends(get_db),
):
    """Platform Admin only: List all store tenants in the Nexus AI platform."""
    tenants, total = await TenantService.list_tenants(page, limit, db)
    total_pages = (total + limit - 1) // limit if total > 0 else 1
    return PaginatedResponse(
        data=[TenantResponse.model_validate(t) for t in tenants],
        pagination=PaginationMeta(
            total=total,
            page=page,
            limit=limit,
            total_pages=total_pages,
        ),
    )
