import base64
import hashlib
import hmac
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import ShopifyVerificationError
from app.core.logging import logger
from app.core.redis import get_cache
from app.models.shopify import ShopifyStore
from app.models.shopify_webhook import ShopifyWebhookEvent


class ShopifyWebhookHandler:
    MAX_WEBHOOK_AGE_MINUTES = 15

    @staticmethod
    def verify_webhook_hmac(raw_body: bytes, hmac_header: str, shared_secret: str) -> bool:
        """Verify Shopify X-Shopify-Hmac-SHA256 signature using constant-time comparison."""
        if not raw_body or not hmac_header or not shared_secret:
            return False

        calculated_hmac = base64.b64encode(
            hmac.new(shared_secret.encode("utf-8"), raw_body, hashlib.sha256).digest()
        ).decode("utf-8")

        return hmac.compare_digest(calculated_hmac, hmac_header)

    @staticmethod
    def is_timestamp_fresh(triggered_at: Optional[str]) -> bool:
        """Reject replayed webhooks older than MAX_WEBHOOK_AGE_MINUTES when X-Shopify-Triggered-At is supplied."""
        if not triggered_at:
            return True
        try:
            normalized = triggered_at.replace("Z", "+00:00")
            ts = datetime.fromisoformat(normalized)
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=timezone.utc)
            age = datetime.now(timezone.utc) - ts
            return age <= timedelta(minutes=ShopifyWebhookHandler.MAX_WEBHOOK_AGE_MINUTES)
        except ValueError:
            return False

    @staticmethod
    async def check_replay_attack(
        webhook_id: str,
        shop_domain: str = "default",
        topic: str = "unknown",
        raw_body: bytes = b"",
        tenant_id: Optional[str] = None,
        db: Optional[AsyncSession] = None,
    ) -> bool:
        """Prevent replay and duplicate delivery attacks via fast cache + durable DB log."""
        if not webhook_id:
            return False

        cache = await get_cache()
        cache_key = f"shopify_webhook_seen:{shop_domain}:{webhook_id}"
        if await cache.get(cache_key):
            return True

        if db is not None:
            existing = (
                await db.execute(
                    select(ShopifyWebhookEvent).where(
                        ShopifyWebhookEvent.webhook_id == webhook_id,
                        ShopifyWebhookEvent.shop_domain == shop_domain,
                    )
                )
            ).scalar_one_or_none()
            if existing:
                await cache.set(cache_key, "1", ex=3600)
                return True

            payload_hash = hashlib.sha256(raw_body).hexdigest() if raw_body else ""
            try:
                db.add(
                    ShopifyWebhookEvent(
                        webhook_id=webhook_id,
                        shop_domain=shop_domain,
                        tenant_id=tenant_id,
                        topic=topic,
                        payload_sha256=payload_hash,
                    )
                )
                await db.commit()
            except IntegrityError:
                await db.rollback()
                await cache.set(cache_key, "1", ex=3600)
                return True

        await cache.set(cache_key, "1", ex=3600)
        return False

    @classmethod
    async def process_webhook(
        cls,
        topic: str,
        shop_domain: str,
        raw_body: bytes,
        hmac_header: str,
        webhook_id: Optional[str] = None,
        shared_secret: Optional[str] = None,
        triggered_at: Optional[str] = None,
        db: Optional[AsyncSession] = None,
    ) -> Dict[str, Any]:
        """Validate HMAC signature, timestamp freshness, duplicate delivery, and handle topic safely."""
        secret = shared_secret or settings.SHOPIFY_API_SECRET

        tenant_id: Optional[str] = None
        store: Optional[ShopifyStore] = None
        if db is not None and shop_domain and shop_domain != "unknown":
            store = (
                await db.execute(
                    select(ShopifyStore).where(ShopifyStore.shop_domain == shop_domain)
                )
            ).scalar_one_or_none()
            if store:
                tenant_id = store.tenant_id
                if not shared_secret and store.webhook_secret:
                    secret = store.webhook_secret

        if not cls.verify_webhook_hmac(raw_body, hmac_header, secret):
            logger.warning("Shopify webhook HMAC signature verification failed.", topic=topic, shop=shop_domain)
            raise ShopifyVerificationError("Invalid HMAC signature.")

        if not cls.is_timestamp_fresh(triggered_at):
            logger.warning("Stale Shopify webhook timestamp rejected.", topic=topic, shop=shop_domain)
            raise ShopifyVerificationError("Webhook timestamp expired (replay protection).")

        dedup_id = webhook_id or hashlib.sha256(f"{topic}:{shop_domain}".encode() + raw_body).hexdigest()
        if await cls.check_replay_attack(
            webhook_id=dedup_id,
            shop_domain=shop_domain,
            topic=topic,
            raw_body=raw_body,
            tenant_id=tenant_id,
            db=db,
        ):
            logger.warning("Duplicate/replay Shopify webhook detected.", webhook_id=dedup_id, shop=shop_domain)
            return {"status": "ignored", "reason": "replay_detected", "webhook_id": dedup_id}

        # Topic synchronization actions
        if db is not None and store is not None and topic == "app/uninstalled":
            store.is_active = False
            await db.commit()

        if tenant_id and (
            topic.startswith("products/")
            or topic.startswith("inventory_")
            or topic in ("app/uninstalled", "shop/update")
        ):
            from app.services.shopify.client import ShopifyClient
            ShopifyClient.invalidate_catalog_cache(tenant_id)

        logger.info(
            "Shopify webhook validated and synchronized.",
            topic=topic,
            shop=shop_domain,
            tenant_id=tenant_id,
        )
        return {
            "status": "processed",
            "topic": topic,
            "shop": shop_domain,
            "tenant_id": tenant_id,
            "webhook_id": dedup_id,
        }


shopify_webhook_handler = ShopifyWebhookHandler()
