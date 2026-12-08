import asyncio
import re
import time
from typing import Any, Dict, List, Optional, Tuple
import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import AsyncSessionFactory
from app.core.exceptions import NexusException, ShopifyVerificationError
from app.core.logging import logger
from app.core.security import decrypt_secret
from app.models.shopify import ShopifyStore
from app.models.tenant import Tenant
from app.schemas.shopify import (
    ShopifyFulfillment,
    ShopifyOrder,
    ShopifyOrderItem,
    ShopifyProduct,
    ShopifyProductVariant,
)
from app.services.shopify.mock_provider import mock_shopify


class ShopifyClient:
    """Hardened async Shopify Admin REST API client with pagination, rate-limit backoff, SKU & inventory lookup."""

    API_VERSION = "2025-01"
    MAX_PAGES = 10
    REQUEST_TIMEOUT_SECONDS = 10.0
    MAX_RETRIES = 3
    CATALOG_CACHE_TTL_SECONDS = 30.0
    _catalog_cache: Dict[Tuple[str, str], Tuple[float, List[ShopifyProduct]]] = {}

    @classmethod
    def invalidate_catalog_cache(cls, tenant_id: Optional[str] = None) -> None:
        """Clear cached live Shopify catalogs on webhook updates or disconnects."""
        if tenant_id is None:
            cls._catalog_cache.clear()
            return
        keys = [k for k in cls._catalog_cache if k[0] == tenant_id]
        for k in keys:
            cls._catalog_cache.pop(k, None)

    def __init__(self, tenant_id: str, db: Optional[AsyncSession] = None):
        self.tenant_id = tenant_id
        self.db = db

    async def _get_store_and_demo_flag(self) -> Tuple[Optional[ShopifyStore], bool]:
        """Resolve active ShopifyStore and whether tenant explicitly enabled demo_mode."""
        async def _query(session: AsyncSession) -> Tuple[Optional[ShopifyStore], bool]:
            store_res = await session.execute(
                select(ShopifyStore).where(
                    ShopifyStore.tenant_id == self.tenant_id,
                    ShopifyStore.is_active == True,
                )
            )
            store = store_res.scalar_one_or_none()
            tenant_res = await session.execute(
                select(Tenant).where(Tenant.id == self.tenant_id)
            )
            tenant = tenant_res.scalar_one_or_none()
            demo_mode = bool((tenant.settings or {}).get("demo_mode", False)) if tenant else False
            return store, demo_mode

        if self.db is not None:
            return await _query(self.db)

        try:
            async with AsyncSessionFactory() as session:
                return await _query(session)
        except Exception:
            return None, False

    async def _get_store_record(self) -> Optional[ShopifyStore]:
        store, _ = await self._get_store_and_demo_flag()
        return store

    @staticmethod
    def _should_use_mock(store: Optional[ShopifyStore], demo_mode: bool) -> bool:
        """Never fall back to mock data when a live store is connected unless explicit demo_mode/test flag is set."""
        if settings.USE_MOCK_SHOPIFY:
            return True
        if demo_mode:
            return True
        return store is None

    @staticmethod
    def _strip_html(raw_html: Optional[str]) -> str:
        if not raw_html:
            return ""
        return re.sub(r"<[^>]+>", " ", raw_html).strip()

    @staticmethod
    def _extract_next_link(link_header: Optional[str]) -> Optional[str]:
        """Parse RFC-8288 Shopify Link header for rel="next" cursor URL."""
        if not link_header:
            return None
        for part in link_header.split(","):
            if 'rel="next"' in part or "rel='next'" in part:
                match = re.search(r"<([^>]+)>", part)
                if match:
                    return match.group(1)
        return None

    async def _request_with_backoff(
        self,
        client: httpx.AsyncClient,
        method: str,
        url: str,
        headers: Dict[str, str],
        params: Optional[Dict[str, Any]] = None,
    ) -> httpx.Response:
        """Execute Shopify API request respecting 429 Retry-After, call bucket limits, and exponential backoff."""
        last_exc: Optional[Exception] = None
        for attempt in range(self.MAX_RETRIES + 1):
            try:
                resp = await client.request(method, url, headers=headers, params=params)
                # Respect Shopify leaky-bucket rate limit header if nearing saturation
                call_limit = resp.headers.get("X-Shopify-Shop-Api-Call-Limit", "")
                if "/" in call_limit:
                    try:
                        used_str, max_str = call_limit.split("/", 1)
                        if int(used_str) >= max(1, int(max_str) - 3):
                            await asyncio.sleep(0.25)
                    except ValueError:
                        pass

                if resp.status_code == 429:
                    retry_after_raw = resp.headers.get("Retry-After", "0.5")
                    try:
                        wait_s = min(float(retry_after_raw), 3.0)
                    except ValueError:
                        wait_s = 0.5
                    if attempt < self.MAX_RETRIES:
                        logger.warning(
                            "Shopify API rate limit (429); backing off.",
                            tenant_id=self.tenant_id,
                            wait_seconds=wait_s,
                            attempt=attempt + 1,
                        )
                        await asyncio.sleep(wait_s)
                        continue
                    resp.raise_for_status()

                if resp.status_code in (500, 502, 503, 504) and attempt < self.MAX_RETRIES:
                    delay = min(2.0, 0.2 * (2 ** attempt))
                    await asyncio.sleep(delay)
                    continue

                resp.raise_for_status()
                return resp
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_exc = exc
                if attempt < self.MAX_RETRIES:
                    delay = min(2.0, 0.2 * (2 ** attempt))
                    await asyncio.sleep(delay)
                    continue
                raise

        if last_exc:
            raise last_exc
        raise ShopifyVerificationError("Shopify API request failed after retries.")

    @classmethod
    def _parse_product(cls, p: Dict[str, Any]) -> ShopifyProduct:
        variants = []
        for v in p.get("variants") or []:
            qty = int(v.get("inventory_quantity") or 0)
            policy = v.get("inventory_policy")
            management = v.get("inventory_management")
            available = True if (management is None or policy == "continue" or qty > 0) else False
            variants.append(
                ShopifyProductVariant(
                    id=str(v.get("id", "")),
                    title=v.get("title") or "Default",
                    price=str(v.get("price") or "0.00"),
                    sku=v.get("sku") or "",
                    inventory_quantity=qty,
                    available=available,
                )
            )

        images = [img.get("src") for img in (p.get("images") or []) if img.get("src")]
        if not images and isinstance(p.get("image"), dict) and p["image"].get("src"):
            images.append(p["image"]["src"])

        return ShopifyProduct(
            id=str(p.get("id", "")),
            title=p.get("title", ""),
            description=cls._strip_html(p.get("body_html")),
            vendor=p.get("vendor", ""),
            product_type=p.get("product_type", ""),
            tags=[t.strip() for t in (p.get("tags") or "").split(",") if t.strip()],
            variants=variants,
            images=images,
            source="shopify_admin_api",
        )

    @staticmethod
    def _extract_budget_bounds(query: str) -> Tuple[Optional[float], Optional[float]]:
        q = query.lower()
        max_price: Optional[float] = None
        min_price: Optional[float] = None
        m_max = re.search(r"\b(?:under|below|less\s+than|cheaper\s+than|max(?:imum)?)\s*\$?(\d+(?:\.\d+)?)", q)
        if m_max:
            try:
                max_price = float(m_max.group(1))
            except ValueError:
                pass
        m_min = re.search(r"\b(?:over|above|more\s+than|at\s+least|min(?:imum)?)\s*\$?(\d+(?:\.\d+)?)", q)
        if m_min:
            try:
                min_price = float(m_min.group(1))
            except ValueError:
                pass
        return min_price, max_price

    @classmethod
    def _score_products(cls, products: List[ShopifyProduct], query: str) -> List[ShopifyProduct]:
        q = query.lower().strip()
        if not q:
            return products
        min_price, max_price = cls._extract_budget_bounds(q)
        stop_words = {
            "the", "for", "and", "with", "can", "you", "best", "any", "show", "find",
            "me", "recommend", "need", "what", "are", "have", "does", "come", "in",
            "available", "stock", "price", "cost", "how", "much", "about", "tell",
            "under", "below", "over", "above", "less", "more", "than", "sizes",
            "size", "colors", "color", "colour", "colours", "variants", "variant",
            "options", "option",
        }
        tokens = [t for t in re.findall(r"\b[a-z0-9]{2,}\b", q) if t not in stop_words and not t.isdigit()]

        candidate_products = products
        if min_price is not None or max_price is not None:
            filtered = []
            for p in products:
                prices: List[float] = []
                for v in p.variants:
                    try:
                        prices.append(float(v.price))
                    except (TypeError, ValueError):
                        pass
                if not prices:
                    continue
                ok_min = True if min_price is None else any(pr >= min_price for pr in prices)
                ok_max = True if max_price is None else any(pr <= max_price for pr in prices)
                if ok_min and ok_max:
                    filtered.append(p)
            if filtered:
                candidate_products = filtered

        if not tokens:
            return candidate_products

        scored: List[Tuple[int, ShopifyProduct]] = []
        for p in candidate_products:
            sku_list = [v.sku.lower() for v in p.variants if v.sku]
            variant_titles = " ".join((v.title or "").lower() for v in p.variants)
            title_lower = p.title.lower()
            tags_lower = [t.lower() for t in p.tags]
            searchable = " ".join([
                title_lower,
                p.description.lower(),
                p.product_type.lower(),
                p.vendor.lower(),
                " ".join(tags_lower),
                variant_titles,
                " ".join(sku_list),
            ])
            score = 0
            if q in searchable:
                score += 10
            for sku in sku_list:
                if sku == q or sku in q:
                    score += 15
            for tok in tokens:
                if tok in sku_list:
                    score += 12
                elif tok in title_lower or any(tok == tag for tag in tags_lower):
                    score += 4
                elif tok in variant_titles or tok in p.product_type.lower():
                    score += 3
                elif tok in searchable:
                    score += 1
            if score > 0:
                scored.append((score, p))

        scored.sort(key=lambda item: item[0], reverse=True)
        return [item[1] for item in scored] if scored else (candidate_products if (min_price or max_price) else [])

    async def _fetch_all_live_products(self, store: ShopifyStore, force_refresh: bool = False) -> List[ShopifyProduct]:
        """Fetch paginated products from live Shopify Admin API with short-TTL tenant caching."""
        cache_key = (self.tenant_id, store.shop_domain)
        now = time.monotonic()
        if not force_refresh:
            cached = self._catalog_cache.get(cache_key)
            if cached and (now - cached[0]) <= self.CATALOG_CACHE_TTL_SECONDS:
                return list(cached[1])

        access_token = decrypt_secret(store.access_token_enc)
        url: Optional[str] = f"https://{store.shop_domain}/admin/api/{self.API_VERSION}/products.json"
        headers = {
            "X-Shopify-Access-Token": access_token,
            "Content-Type": "application/json",
        }
        params: Optional[Dict[str, Any]] = {"limit": 50}
        all_products: List[ShopifyProduct] = []

        async with httpx.AsyncClient(timeout=self.REQUEST_TIMEOUT_SECONDS) as client:
            for _ in range(self.MAX_PAGES):
                if not url:
                    break
                resp = await self._request_with_backoff(client, "GET", url, headers, params=params)
                raw_items = resp.json().get("products", [])
                all_products.extend(self._parse_product(p) for p in raw_items)
                next_url = self._extract_next_link(resp.headers.get("Link"))
                url = next_url
                params = None  # Cursor pagination URLs already contain page_info query param

        if len(self._catalog_cache) > 250:
            self._catalog_cache.clear()
        self._catalog_cache[cache_key] = (now, all_products)
        return list(all_products)

    async def search_products(self, query: str) -> List[ShopifyProduct]:
        """Search store products by title, description, tags, or SKU without fabricating live store data."""
        store, demo_mode = await self._get_store_and_demo_flag()
        if self._should_use_mock(store, demo_mode):
            return mock_shopify.search_products(query)

        assert store is not None
        try:
            products = await self._fetch_all_live_products(store)
            matched = self._score_products(products, query)
            return matched if matched else products[:10]
        except Exception as exc:
            logger.error(
                "Live Shopify product API failed; refusing mock fallback for connected store.",
                tenant_id=self.tenant_id,
                shop_domain=store.shop_domain,
                error=str(exc),
            )
            raise NexusException(
                status_code=502,
                detail=f"Unable to retrieve live product catalog from {store.shop_domain}.",
                error_code="SHOPIFY_UPSTREAM_ERROR",
            ) from exc

    async def get_product_by_sku(self, sku: str) -> Optional[ShopifyProduct]:
        """Exact case-insensitive SKU lookup across connected store or authorized demo catalog."""
        clean_sku = sku.strip().lower()
        if not clean_sku:
            return None
        products = await self.get_all_products()
        for product in products:
            if any(v.sku.lower() == clean_sku for v in product.variants):
                return product
        return None

    async def get_inventory_summary(self, sku_or_query: str) -> List[Dict[str, Any]]:
        """Retrieve accurate inventory counts per variant without fabricating stock quantities."""
        by_sku = await self.get_product_by_sku(sku_or_query)
        candidates = [by_sku] if by_sku else await self.search_products(sku_or_query)
        summaries: List[Dict[str, Any]] = []
        for product in candidates[:5]:
            summaries.append(
                {
                    "product_id": product.id,
                    "title": product.title,
                    "source": product.source,
                    "variants": [
                        {
                            "variant_id": v.id,
                            "title": v.title,
                            "sku": v.sku,
                            "price": v.price,
                            "inventory_quantity": v.inventory_quantity,
                            "available": v.available,
                        }
                        for v in product.variants
                    ],
                }
            )
        return summaries

    async def get_all_products(self) -> List[ShopifyProduct]:
        store, demo_mode = await self._get_store_and_demo_flag()
        if self._should_use_mock(store, demo_mode):
            return mock_shopify.get_all_products()
        assert store is not None
        try:
            return await self._fetch_all_live_products(store)
        except Exception as exc:
            logger.error(
                "Live Shopify catalog fetch failed.",
                tenant_id=self.tenant_id,
                shop_domain=store.shop_domain,
                error=str(exc),
            )
            raise NexusException(
                status_code=502,
                detail=f"Unable to retrieve live product catalog from {store.shop_domain}.",
                error_code="SHOPIFY_UPSTREAM_ERROR",
            ) from exc

    async def verify_and_get_order(
        self,
        order_number: str,
        email: Optional[str] = None,
        phone_last4: Optional[str] = None,
    ) -> Tuple[bool, Optional[ShopifyOrder], str]:
        """Customer Order Verification: Never expose order details without verified email or phone."""
        store, demo_mode = await self._get_store_and_demo_flag()
        if self._should_use_mock(store, demo_mode):
            return mock_shopify.verify_order_ownership(
                order_number=order_number,
                email=email,
                phone_last4=phone_last4,
            )

        assert store is not None
        access_token = decrypt_secret(store.access_token_enc)
        clean_num = order_number.lstrip("#").strip()
        url = f"https://{store.shop_domain}/admin/api/{self.API_VERSION}/orders.json"
        headers = {
            "X-Shopify-Access-Token": access_token,
            "Content-Type": "application/json",
        }
        params = {"name": f"#{clean_num}", "status": "any"}

        try:
            async with httpx.AsyncClient(timeout=self.REQUEST_TIMEOUT_SECONDS) as client:
                resp = await self._request_with_backoff(client, "GET", url, headers, params=params)
                orders = resp.json().get("orders", [])
                if not orders:
                    return False, None, f"Order #{clean_num} was not found in {store.shop_domain}."

                raw_order = orders[0]
                customer_obj = raw_order.get("customer") or {}
                order_email = (
                    raw_order.get("email")
                    or raw_order.get("contact_email")
                    or customer_obj.get("email")
                    or ""
                )
                order_phone = (
                    raw_order.get("phone")
                    or customer_obj.get("phone")
                    or (raw_order.get("shipping_address") or {}).get("phone")
                    or ""
                )

                email_match = bool(email and order_email and email.lower().strip() == order_email.lower().strip())
                phone_match = False
                if phone_last4 and order_phone:
                    digits = "".join(c for c in order_phone if c.isdigit())
                    last4_clean = "".join(c for c in phone_last4 if c.isdigit())
                    if last4_clean and digits.endswith(last4_clean):
                        phone_match = True

                if not (email_match or phone_match):
                    return (
                        False,
                        None,
                        "Verification failed: Email or phone does not match order records.",
                    )

                line_items = [
                    ShopifyOrderItem(
                        title=item.get("name") or item.get("title") or "Item",
                        quantity=int(item.get("quantity") or 1),
                        price=str(item.get("price") or "0.00"),
                        sku=item.get("sku") or "",
                    )
                    for item in (raw_order.get("line_items") or [])
                ]

                fulfillments = [
                    ShopifyFulfillment(
                        id=str(f.get("id", "")),
                        tracking_company=f.get("tracking_company"),
                        tracking_number=f.get("tracking_number"),
                        tracking_url=f.get("tracking_url"),
                        status=f.get("shipment_status") or f.get("status") or "fulfilled",
                    )
                    for f in (raw_order.get("fulfillments") or [])
                ]

                ship_addr = raw_order.get("shipping_address") or {}

                verified_order = ShopifyOrder(
                    id=str(raw_order.get("id", "")),
                    order_number=str(raw_order.get("order_number") or clean_num),
                    customer_email=order_email,
                    customer_phone=order_phone or None,
                    created_at=raw_order.get("created_at", ""),
                    financial_status=raw_order.get("financial_status") or "paid",
                    fulfillment_status=raw_order.get("fulfillment_status") or "unfulfilled",
                    currency=raw_order.get("currency", "USD"),
                    total_price=str(raw_order.get("total_price", "0.00")),
                    line_items=line_items,
                    fulfillments=fulfillments,
                    shipping_address={
                        "city": ship_addr.get("city", ""),
                        "province": ship_addr.get("province", ""),
                        "country": ship_addr.get("country", ""),
                        "zip": ship_addr.get("zip", ""),
                    },
                    source="shopify_admin_api",
                )
                return True, verified_order, "Verification successful."
        except Exception as exc:
            logger.error(
                "Live Shopify Order API error; refusing mock order fallback.",
                tenant_id=self.tenant_id,
                shop_domain=store.shop_domain,
                error=str(exc),
            )
            return (
                False,
                None,
                f"Unable to contact connected Shopify store {store.shop_domain} to verify Order #{clean_num}.",
            )
