from typing import List, Optional
from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import RoleChecker, get_current_tenant, get_customer_tenant, get_current_user
from app.core.database import get_db
from app.models.shopify import ShopifyStore
from app.models.tenant import Tenant
from app.models.user import User
from app.schemas.common import ApiResponse, PaginatedResponse, PaginationMeta
from app.schemas.conversation import (
    ConversationCreate,
    ConversationFeedback,
    ConversationResponse,
    MessageCreate,
    MessageResponse,
    StorefrontConfigResponse,
)
from app.services.conversation_service import conversation_service
from app.services.security.rate_limiter import rate_limiter

router = APIRouter(prefix="/conversations", tags=["Conversations"])


@router.get("/storefront-config", response_model=ApiResponse[StorefrontConfigResponse])
async def get_storefront_config(
    current_tenant: Tenant = Depends(get_customer_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Return safe public store branding and assistant config for the customer chat UI."""
    settings_dict = current_tenant.settings or {}
    assistant_name = str(settings_dict.get("assistant_name") or "Aria").strip()
    welcome_message = str(
        settings_dict.get("welcome_message")
        or f"Hi! I'm {assistant_name}, your {current_tenant.name} assistant."
    ).strip()
    store = (
        await db.execute(
            select(ShopifyStore).where(
                ShopifyStore.tenant_id == current_tenant.id,
                ShopifyStore.is_active == True,
            )
        )
    ).scalar_one_or_none()
    return ApiResponse(
        data=StorefrontConfigResponse(
            tenant_name=current_tenant.name,
            tenant_slug=current_tenant.slug,
            assistant_name=assistant_name,
            welcome_message=welcome_message,
            shopify_connected=bool(store),
            shop_domain=store.shop_domain if store else None,
        )
    )


@router.post("", response_model=ApiResponse[ConversationResponse], status_code=status.HTTP_201_CREATED)
async def create_conversation(
    request: Request,
    payload: ConversationCreate,
    current_tenant: Tenant = Depends(get_customer_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Initialize a new customer support conversation session."""
    client_ip = request.client.host if request.client else "unknown"
    await rate_limiter.check_rate_limit(f"conv_create:{current_tenant.id}:{client_ip}", limit=60, window_seconds=60)
    conv = await conversation_service.create_conversation(
        tenant_id=current_tenant.id,
        customer_email=payload.customer_email,
        channel=payload.channel,
        db=db,
    )
    return ApiResponse(
        data=ConversationResponse.model_validate(conv),
        message="Conversation session initialized.",
    )


@router.get("/{conversation_id}", response_model=ApiResponse[ConversationResponse])
async def get_conversation(
    conversation_id: str,
    current_tenant: Tenant = Depends(get_customer_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve conversation details and full message transcript."""
    conv = await conversation_service.get_conversation(current_tenant.id, conversation_id, db)
    return ApiResponse(data=ConversationResponse.model_validate(conv))


@router.post("/{conversation_id}/messages", response_model=ApiResponse[MessageResponse])
async def send_customer_message(
    request: Request,
    conversation_id: str,
    payload: MessageCreate,
    current_tenant: Tenant = Depends(get_customer_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Process customer message through LangGraph Multi-Agent workflow."""
    client_ip = request.client.host if request.client else "unknown"
    await rate_limiter.check_rate_limit(f"chat_msg:{current_tenant.id}:{client_ip}", limit=120, window_seconds=60)
    asst_msg, _ = await conversation_service.process_customer_message(
        tenant_id=current_tenant.id,
        conversation_id=conversation_id,
        content=payload.content,
        customer_email=payload.customer_email,
        db=db,
    )
    return ApiResponse(
        data=MessageResponse.model_validate(asst_msg),
        message="Message processed by AI agent team.",
    )


@router.post("/{conversation_id}/feedback", response_model=ApiResponse[ConversationResponse])
async def submit_feedback(
    conversation_id: str,
    payload: ConversationFeedback,
    current_tenant: Tenant = Depends(get_customer_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Submit CSAT customer satisfaction rating (1-5) and mark conversation resolved."""
    conv = await conversation_service.submit_csat(
        tenant_id=current_tenant.id,
        conversation_id=conversation_id,
        rating=payload.csat_rating,
        db=db,
    )
    return ApiResponse(data=ConversationResponse.model_validate(conv), message="Feedback recorded.")


@router.get("", response_model=PaginatedResponse[ConversationResponse])
async def list_conversations(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    current_tenant: Tenant = Depends(get_current_tenant),
    current_user: User = Depends(RoleChecker(["store_owner", "support_agent", "platform_admin"])),
    db: AsyncSession = Depends(get_db),
):
    """List all conversations for the merchant admin dashboard."""
    convs, total = await conversation_service.list_conversations(
        tenant_id=current_tenant.id,
        page=page,
        limit=limit,
        db=db,
    )
    total_pages = (total + limit - 1) // limit if total > 0 else 1
    return PaginatedResponse(
        data=[ConversationResponse.model_validate(c) for c in convs],
        pagination=PaginationMeta(total=total, page=page, limit=limit, total_pages=total_pages),
    )
