import hashlib
import hmac
import json
import secrets
from typing import Dict, Optional
from urllib.parse import urlencode
import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import NexusException
from app.core.logging import logger
from app.core.redis import get_cache
from app.core.security import encrypt_secret
from app.models.shopify import ShopifyStore


class ShopifyOAuth:
    @staticmethod
    def clean_shop_domain(shop_domain: str) -> str:
        clean = shop_domain.replace("https://", "").replace("http://", "").strip().rstrip("/")
        if clean and "." not in clean:
            clean = f"{clean}.myshopify.com"
        return clean.lower()

    @staticmethod
    def verify_callback_hmac(query_params: Dict[str, str], shared_secret: str) -> bool:
        """Verify Shopify OAuth callback HMAC query signature."""
        provided_hmac = query_params.get("hmac")
        if not provided_hmac:
            return False
        filtered = {k: v for k, v in query_params.items() if k not in ("hmac", "signature")}
        message = "&".join(f"{k}={v}" for k, v in sorted(filtered.items()))
        digest = hmac.new(
            shared_secret.encode("utf-8"),
            message.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        return hmac.compare_digest(digest, provided_hmac)

    @classmethod
    async def get_authorization_url(cls, shop_domain: str, tenant_id: Optional[str] = None) -> str:
        """Generate secure OAuth authorization redirect URL with anti-CSRF state nonce."""
        clean_domain = cls.clean_shop_domain(shop_domain)
        state_nonce = secrets.token_urlsafe(32)

        cache = await get_cache()
        state_payload = json.dumps({"nonce": state_nonce, "tenant_id": tenant_id})
        await cache.set(f"shopify_oauth_state:{clean_domain}", state_payload, ex=600)  # 10 min TTL

        params = urlencode({
            "client_id": settings.SHOPIFY_API_KEY,
            "scope": settings.SHOPIFY_SCOPES,
            "redirect_uri": settings.SHOPIFY_REDIRECT_URI,
            "state": state_nonce,
        })
        return f"https://{clean_domain}/admin/oauth/authorize?{params}"

    @classmethod
    async def _upsert_store_token(
        cls,
        clean_domain: str,
        access_token: str,
        scopes: str,
        tenant_id: str,
        db: AsyncSession,
    ) -> ShopifyStore:
        encrypted_token = encrypt_secret(access_token)
        existing = await db.execute(select(ShopifyStore).where(ShopifyStore.tenant_id == tenant_id))
        store = existing.scalar_one_or_none()

        if store:
            store.shop_domain = clean_domain
            store.access_token_enc = encrypted_token
            store.scopes = scopes
            store.is_active = True
        else:
            store = ShopifyStore(
                tenant_id=tenant_id,
                shop_domain=clean_domain,
                access_token_enc=encrypted_token,
                scopes=scopes,
                is_active=True,
            )
            db.add(store)

        await db.commit()
        await db.refresh(store)
        logger.info("Shopify store installed successfully", tenant_id=tenant_id, domain=clean_domain)
        return store

    @classmethod
    async def exchange_token_and_install(
        cls,
        shop_domain: str,
        code: str,
        state: str,
        db: AsyncSession,
        tenant_id: Optional[str] = None,
        query_params: Optional[Dict[str, str]] = None,
    ) -> ShopifyStore:
        """Verify state nonce, exchange authorization code for access token, encrypt and save."""
        clean_domain = cls.clean_shop_domain(shop_domain)
        cache = await get_cache()
        raw_state = await cache.get(f"shopify_oauth_state:{clean_domain}")

        if not raw_state:
            raise NexusException(status_code=400, detail="Invalid or expired OAuth state parameter.")

        try:
            state_obj = json.loads(raw_state)
            expected_nonce = state_obj.get("nonce")
            resolved_tenant_id = tenant_id or state_obj.get("tenant_id")
        except Exception:
            expected_nonce = raw_state
            resolved_tenant_id = tenant_id

        if not expected_nonce or expected_nonce != state:
            raise NexusException(status_code=400, detail="Invalid or expired OAuth state parameter.")
        if not resolved_tenant_id:
            raise NexusException(status_code=400, detail="Missing tenant context for OAuth callback.")

        await cache.delete(f"shopify_oauth_state:{clean_domain}")

        if settings.USE_MOCK_SHOPIFY or settings.SHOPIFY_API_KEY.startswith("mock"):
            access_token = f"shpat_mock_{secrets.token_hex(16)}"
            scopes = settings.SHOPIFY_SCOPES
        else:
            if query_params and "hmac" in query_params:
                if not cls.verify_callback_hmac(query_params, settings.SHOPIFY_API_SECRET):
                    raise NexusException(status_code=401, detail="Invalid Shopify callback HMAC signature.")

            token_url = f"https://{clean_domain}/admin/oauth/access_token"
            payload = {
                "client_id": settings.SHOPIFY_API_KEY,
                "client_secret": settings.SHOPIFY_API_SECRET,
                "code": code,
            }
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(token_url, json=payload)
                resp.raise_for_status()
                token_data = resp.json()
                access_token = token_data["access_token"]
                scopes = token_data.get("scope", settings.SHOPIFY_SCOPES)

        return await cls._upsert_store_token(clean_domain, access_token, scopes, resolved_tenant_id, db)

    @classmethod
    async def connect_with_client_credentials(
        cls,
        shop_domain: str,
        tenant_id: str,
        db: AsyncSession,
    ) -> ShopifyStore:
        """Connect a Dev Dashboard organization store directly via OAuth Client Credentials grant."""
        clean_domain = cls.clean_shop_domain(shop_domain)
        if settings.USE_MOCK_SHOPIFY or settings.SHOPIFY_API_KEY.startswith("mock"):
            access_token = f"shpat_mock_{secrets.token_hex(16)}"
            scopes = settings.SHOPIFY_SCOPES
        else:
            token_url = f"https://{clean_domain}/admin/oauth/access_token"
            payload = {
                "client_id": settings.SHOPIFY_API_KEY,
                "client_secret": settings.SHOPIFY_API_SECRET,
                "grant_type": "client_credentials",
            }
            try:
                async with httpx.AsyncClient(timeout=15.0) as client:
                    resp = await client.post(token_url, json=payload)
                    if resp.status_code >= 400:
                        detail = resp.text[:300]
                        raise NexusException(
                            status_code=400,
                            detail=f"Shopify rejected client credentials for '{clean_domain}': {detail}",
                        )
                    token_data = resp.json()
                    access_token = token_data["access_token"]
                    scopes = token_data.get("scope", settings.SHOPIFY_SCOPES)
            except NexusException:
                raise
            except Exception as exc:
                raise NexusException(
                    status_code=502,
                    detail=f"Failed to connect to Shopify store '{clean_domain}': {str(exc)}",
                )

        return await cls._upsert_store_token(clean_domain, access_token, scopes, tenant_id, db)


shopify_oauth = ShopifyOAuth()
