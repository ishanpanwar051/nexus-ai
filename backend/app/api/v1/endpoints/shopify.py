from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, Header, Query, Request, status
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import RoleChecker, get_current_tenant, get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.core.exceptions import ShopifyVerificationError
from app.models.shopify import ShopifyStore
from app.models.tenant import Tenant
from app.models.user import User
from app.schemas.common import ApiResponse
from app.schemas.shopify import (
    OrderVerificationQuery,
    ShopifyInstallRequest,
    ShopifyOrder,
    ShopifyProduct,
    ShopifyStoreResponse,
)
from app.services.shopify.client import ShopifyClient
from app.services.shopify.oauth import shopify_oauth
from app.services.shopify.webhooks import shopify_webhook_handler

router = APIRouter(prefix="/shopify", tags=["Shopify Integration"])


@router.get("/status", response_model=ApiResponse[Dict[str, Any]])
async def get_shopify_status(
    current_tenant: Tenant = Depends(get_current_tenant),
    current_user: User = Depends(RoleChecker(["store_owner", "support_agent", "platform_admin"])),
    db: AsyncSession = Depends(get_db),
):
    """Inspect whether the current tenant has an active connected Shopify store."""
    res = await db.execute(
        select(ShopifyStore).where(
            ShopifyStore.tenant_id == current_tenant.id,
            ShopifyStore.is_active == True,
        )
    )
    store = res.scalar_one_or_none()
    is_live = bool(store and not settings.USE_MOCK_SHOPIFY)
    return ApiResponse(
        data={
            "connected": bool(store),
            "mode": "live" if is_live else "mock",
            "shop_domain": store.shop_domain if store else None,
            "scopes": store.scopes if store else settings.SHOPIFY_SCOPES,
            "installed_at": store.installed_at.isoformat() if store and store.installed_at else None,
            "app_configured": bool(settings.SHOPIFY_API_KEY and not settings.SHOPIFY_API_KEY.startswith("mock")),
        },
        message="Shopify integration status retrieved.",
    )


@router.post("/connect", response_model=ApiResponse[ShopifyStoreResponse])
async def connect_shopify_store(
    payload: ShopifyInstallRequest,
    current_tenant: Tenant = Depends(get_current_tenant),
    current_user: User = Depends(RoleChecker(["store_owner", "platform_admin"])),
    db: AsyncSession = Depends(get_db),
):
    """Connect a Dev Dashboard organization store directly via OAuth Client Credentials grant."""
    store = await shopify_oauth.connect_with_client_credentials(
        shop_domain=payload.shop_domain,
        tenant_id=current_tenant.id,
        db=db,
    )
    return ApiResponse(
        data=ShopifyStoreResponse.model_validate(store),
        message=f"Shopify store '{store.shop_domain}' connected successfully.",
    )


@router.get("/authorize", response_model=ApiResponse[str])
async def get_shopify_oauth_url(
    shop: str = Query(..., description="Shop myshopify domain, e.g. mystore.myshopify.com"),
    current_tenant: Tenant = Depends(get_current_tenant),
    current_user: User = Depends(RoleChecker(["store_owner", "platform_admin"])),
):
    """Generate authorized Shopify OAuth installation redirect URL."""
    auth_url = await shopify_oauth.get_authorization_url(shop, tenant_id=current_tenant.id)
    return ApiResponse(data=auth_url, message="OAuth authorization URL generated.")


@router.get("/callback")
async def shopify_oauth_callback(
    request: Request,
    shop: str = Query(...),
    code: str = Query(...),
    state: str = Query(...),
    db: AsyncSession = Depends(get_db),
):
    """Handle Shopify browser OAuth redirect, verify HMAC/state, encrypt token, and save store."""
    query_params = {k: v for k, v in request.query_params.items()}
    store = await shopify_oauth.exchange_token_and_install(
        shop_domain=shop,
        code=code,
        state=state,
        db=db,
        query_params=query_params,
    )

    accept = request.headers.get("accept", "")
    if "application/json" in accept and "text/html" not in accept:
        return ApiResponse(
            data=ShopifyStoreResponse.model_validate(store),
            message="Shopify store successfully connected and verified.",
        )

    frontend_origin = settings.CORS_ORIGINS[0] if settings.CORS_ORIGINS else "http://localhost:3000"
    return RedirectResponse(url=f"{frontend_origin}/admin/settings?shopify=connected&shop={store.shop_domain}")


@router.post("/webhooks", status_code=status.HTTP_200_OK)
async def handle_shopify_webhook(
    request: Request,
    x_shopify_topic: Optional[str] = Header(None, alias="X-Shopify-Topic"),
    x_shopify_hmac_sha256: Optional[str] = Header(None, alias="X-Shopify-Hmac-Sha256"),
    x_shopify_shop_domain: Optional[str] = Header(None, alias="X-Shopify-Shop-Domain"),
    x_shopify_webhook_id: Optional[str] = Header(None, alias="X-Shopify-Webhook-Id"),
    x_shopify_triggered_at: Optional[str] = Header(None, alias="X-Shopify-Triggered-At"),
    db: AsyncSession = Depends(get_db),
):
    """Ingest real-time Shopify webhooks with HMAC verification, timestamp checks, and durable replay defense."""
    raw_body = await request.body()
    result = await shopify_webhook_handler.process_webhook(
        topic=x_shopify_topic or "unknown",
        shop_domain=x_shopify_shop_domain or "unknown",
        raw_body=raw_body,
        hmac_header=x_shopify_hmac_sha256 or "",
        webhook_id=x_shopify_webhook_id,
        triggered_at=x_shopify_triggered_at,
        db=db,
    )
    return result


@router.get("/products", response_model=ApiResponse[List[ShopifyProduct]])
async def list_products(
    q: Optional[str] = Query(None),
    current_tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """List or search store products (clearly labeled mock or live)."""
    client = ShopifyClient(tenant_id=current_tenant.id, db=db)
    if q:
        products = await client.search_products(q)
    else:
        products = await client.get_all_products()
    return ApiResponse(data=products, message=f"Found {len(products)} products.")


@router.post("/orders/verify", response_model=ApiResponse[Optional[ShopifyOrder]])
async def verify_order(
    query: OrderVerificationQuery,
    current_tenant: Tenant = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Verify customer ownership before exposing tracking & fulfillment details."""
    client = ShopifyClient(tenant_id=current_tenant.id, db=db)
    verified, order, msg = await client.verify_and_get_order(
        order_number=query.order_number,
        email=query.customer_email,
        phone_last4=query.customer_phone_last4,
    )
    if not verified:
        raise ShopifyVerificationError(msg)
    return ApiResponse(data=order, message=msg)
