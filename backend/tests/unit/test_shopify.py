import base64
import hashlib
import hmac
import pytest
from app.services.shopify.mock_provider import mock_shopify
from app.services.shopify.webhooks import shopify_webhook_handler


def test_mock_shopify_products():
    products = mock_shopify.get_all_products()
    assert len(products) >= 3

    search_shirt = mock_shopify.search_products("Oxford")
    assert len(search_shirt) >= 1
    assert "Oxford" in search_shirt[0].title
    assert search_shirt[0].source == "mock"


def test_mock_shopify_order_verification():
    # Successful match with Email
    ok, order, msg = mock_shopify.verify_order_ownership("1001", email="alice@example.com")
    assert ok is True
    assert order is not None
    assert order.order_number == "1001"

    # Successful match with Phone last 4
    ok_phone, order_phone, _ = mock_shopify.verify_order_ownership("1001", phone_last4="4567")
    assert ok_phone is True
    assert order_phone is not None

    # Failed verification (wrong email)
    fail_email, _, fail_msg = mock_shopify.verify_order_ownership("1001", email="attacker@evil.com")
    assert fail_email is False
    assert "Verification failed" in fail_msg

    # Non-existent order
    not_found, _, _ = mock_shopify.verify_order_ownership("9999", email="alice@example.com")
    assert not_found is False


@pytest.mark.asyncio
async def test_webhook_hmac_verification_and_replay_protection():
    secret = "test_shared_shopify_secret_123"
    body = b'{"id": 12345678, "topic": "orders/fulfilled"}'
    
    # Generate valid signature
    valid_hmac = base64.b64encode(
        hmac.new(secret.encode("utf-8"), body, hashlib.sha256).digest()
    ).decode("utf-8")

    # 1. Valid HMAC should succeed
    is_valid = shopify_webhook_handler.verify_webhook_hmac(body, valid_hmac, secret)
    assert is_valid is True

    # 2. Tampered body should fail
    tampered_body = b'{"id": 12345678, "topic": "orders/fulfilled", "tampered": true}'
    assert shopify_webhook_handler.verify_webhook_hmac(tampered_body, valid_hmac, secret) is False

    # 3. Invalid secret should fail
    assert shopify_webhook_handler.verify_webhook_hmac(body, valid_hmac, "wrong_secret") is False

    # 4. Replay protection
    webhook_id = "wh_unique_test_999"
    first_seen = await shopify_webhook_handler.check_replay_attack(webhook_id)
    assert first_seen is False  # Not a replay

    second_seen = await shopify_webhook_handler.check_replay_attack(webhook_id)
    assert second_seen is True  # Replay detected!


def test_shopify_live_product_parsing_and_scoring():
    from app.services.shopify.client import ShopifyClient

    raw_products = [
        {
            "id": 501,
            "title": "Carbon Gravel Racer",
            "body_html": "<p>Lightweight <strong>carbon</strong> frame for mixed terrain.</p>",
            "vendor": "Velocita",
            "product_type": "Bicycles",
            "tags": "gravel, carbon, bike",
            "variants": [{"id": 901, "title": "54cm", "price": "1999.00", "sku": "GRV-54", "inventory_quantity": 3}],
            "images": [{"src": "https://cdn.example.com/gravel.jpg"}],
        },
        {
            "id": 502,
            "title": "Hydration Bottle",
            "body_html": "<p>Insulated steel bottle.</p>",
            "vendor": "Velocita",
            "product_type": "Accessories",
            "tags": "bottle, hydration",
            "variants": [{"id": 902, "title": "750ml", "price": "29.00", "sku": "BTL-750", "inventory_quantity": 10}],
            "images": [],
        },
    ]

    parsed = [ShopifyClient._parse_product(p) for p in raw_products]
    assert parsed[0].description == "Lightweight  carbon  frame for mixed terrain."
    assert parsed[0].variants[0].available is True
    assert parsed[0].images == ["https://cdn.example.com/gravel.jpg"]

    ranked = ShopifyClient._score_products(parsed, "Can you recommend a carbon bike?")
    assert ranked[0].title == "Carbon Gravel Racer"


def test_shopify_oauth_callback_hmac_verification():
    from app.services.shopify.oauth import ShopifyOAuth

    secret = "test_secret_abc"
    params = {"code": "auth_123", "shop": "demo.myshopify.com", "state": "nonce_xyz", "timestamp": "1700000000"}
    message = "&".join(f"{k}={v}" for k, v in sorted(params.items()))
    sig = hmac.new(secret.encode("utf-8"), message.encode("utf-8"), hashlib.sha256).hexdigest()

    assert ShopifyOAuth.verify_callback_hmac({**params, "hmac": sig}, secret) is True
    assert ShopifyOAuth.verify_callback_hmac({**params, "hmac": "bad_sig"}, secret) is False


def test_mock_shopify_variant_color_and_size_search():
    from app.services.shopify.mock_provider import mock_shopify

    cobalt_matches = mock_shopify.search_products("Cobalt Blue 54cm Apex")
    assert len(cobalt_matches) >= 1
    assert cobalt_matches[0].title == "Apex Carbon Fiber Road Bike"
    assert any("Cobalt Blue" in v.title and v.available for v in cobalt_matches[0].variants)

    helmet_matches = mock_shopify.search_products("AeroPro helmet Pearl White Small")
    assert len(helmet_matches) >= 1
    assert helmet_matches[0].title == "AeroPro Carbon Cycling Helmet"
    assert any("Large (59-63cm) / Cobalt Blue" in v.title and not v.available for v in helmet_matches[0].variants)


@pytest.mark.asyncio
async def test_shopify_live_pagination_and_rate_limit_retry(monkeypatch):
    import httpx
    from app.core.config import settings
    from app.core.security import encrypt_secret
    from app.models.shopify import ShopifyStore
    from app.services.shopify.client import ShopifyClient

    monkeypatch.setattr(settings, "USE_MOCK_SHOPIFY", False)

    fake_store = ShopifyStore(
        tenant_id="tenant-live-1",
        shop_domain="velocita-live.myshopify.com",
        access_token_enc=encrypt_secret("shpat_live_token_123"),
        scopes="read_products,read_orders",
        is_active=True,
    )

    client = ShopifyClient(tenant_id="tenant-live-1")

    async def fake_store_and_demo():
        return fake_store, False

    monkeypatch.setattr(client, "_get_store_and_demo_flag", fake_store_and_demo)

    calls = {"count": 0}

    class FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def request(self, method, url, headers=None, params=None):
            calls["count"] += 1
            req = httpx.Request(method, url)
            if calls["count"] == 1:
                return httpx.Response(429, headers={"Retry-After": "0.01"}, request=req)
            if "page_info=nextpage2" in url:
                return httpx.Response(
                    200,
                    headers={"X-Shopify-Shop-Api-Call-Limit": "13/40"},
                    json={
                        "products": [
                            {
                                "id": 12,
                                "title": "Live Titanium Bottle Cage",
                                "body_html": "<p>Ultra light cage</p>",
                                "vendor": "Velocita Live",
                                "product_type": "Accessories",
                                "tags": "cage, titanium",
                                "variants": [{"id": 112, "title": "Standard", "price": "79.00", "sku": "LIVE-CAGE-01", "inventory_quantity": 9}],
                                "images": [],
                            }
                        ]
                    },
                    request=req,
                )
            return httpx.Response(
                200,
                headers={
                    "Link": '<https://velocita-live.myshopify.com/admin/api/2025-01/products.json?page_info=nextpage2>; rel="next"',
                    "X-Shopify-Shop-Api-Call-Limit": "12/40",
                },
                json={
                    "products": [
                        {
                            "id": 11,
                            "title": "Live Carbon Aero Bike",
                            "body_html": "<p>Live store product</p>",
                            "vendor": "Velocita Live",
                            "product_type": "Bikes",
                            "tags": "road, live",
                            "variants": [{"id": 111, "title": "56cm", "price": "3499.00", "sku": "LIVE-AERO-56", "inventory_quantity": 4}],
                            "images": [],
                        }
                    ]
                },
                request=req,
            )

    monkeypatch.setattr(httpx, "AsyncClient", FakeAsyncClient)

    by_sku = await client.get_product_by_sku("LIVE-CAGE-01")
    assert by_sku is not None
    assert by_sku.title == "Live Titanium Bottle Cage"
    assert by_sku.source == "shopify_admin_api"
    assert calls["count"] == 3  # 429 retry + page 1 + page 2 via Link cursor

    inv = await client.get_inventory_summary("LIVE-AERO-56")
    assert len(inv) == 1
    assert inv[0]["variants"][0]["inventory_quantity"] == 4


@pytest.mark.asyncio
async def test_shopify_live_store_never_falls_back_to_mock(monkeypatch):
    import httpx
    from app.core.config import settings
    from app.core.exceptions import NexusException
    from app.core.security import encrypt_secret
    from app.models.shopify import ShopifyStore
    from app.services.shopify.client import ShopifyClient

    monkeypatch.setattr(settings, "USE_MOCK_SHOPIFY", False)
    fake_store = ShopifyStore(
        tenant_id="tenant-live-strict",
        shop_domain="strict-live.myshopify.com",
        access_token_enc=encrypt_secret("shpat_live_token_abc"),
        scopes="read_products,read_orders",
        is_active=True,
    )
    client = ShopifyClient(tenant_id="tenant-live-strict")

    async def fake_store_and_demo():
        return fake_store, False

    monkeypatch.setattr(client, "_get_store_and_demo_flag", fake_store_and_demo)

    class BrokenAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def request(self, method, url, headers=None, params=None):
            raise httpx.ConnectError("Shopify upstream unreachable")

    monkeypatch.setattr(httpx, "AsyncClient", BrokenAsyncClient)

    # Product lookup MUST raise upstream error instead of silently returning mock products
    with pytest.raises(NexusException):
        await client.search_products("Oxford")

    # Order lookup MUST NOT disclose mock order #1001 when live store fails
    ok, order, msg = await client.verify_and_get_order("1001", email="alice@example.com")
    assert ok is False
    assert order is None
    assert "strict-live.myshopify.com" in msg


@pytest.mark.asyncio
async def test_shopify_webhook_durable_db_dedup_and_timestamp(db_session):
    from datetime import datetime, timedelta, timezone
    from app.core.exceptions import ShopifyVerificationError
    from app.services.shopify.webhooks import ShopifyWebhookHandler

    secret = "wh_durable_secret"
    body = b'{"id": 990011, "status": "paid"}'
    sig = base64.b64encode(hmac.new(secret.encode(), body, hashlib.sha256).digest()).decode()
    fresh_ts = datetime.now(timezone.utc).isoformat()
    stale_ts = (datetime.now(timezone.utc) - timedelta(minutes=30)).isoformat()

    # Stale webhook rejected
    with pytest.raises(ShopifyVerificationError):
        await ShopifyWebhookHandler.process_webhook(
            topic="orders/create",
            shop_domain="dur-shop.myshopify.com",
            raw_body=body,
            hmac_header=sig,
            webhook_id="wh-db-1",
            shared_secret=secret,
            triggered_at=stale_ts,
            db=db_session,
        )

    # Fresh delivery succeeds
    res1 = await ShopifyWebhookHandler.process_webhook(
        topic="orders/create",
        shop_domain="dur-shop.myshopify.com",
        raw_body=body,
        hmac_header=sig,
        webhook_id="wh-db-1",
        shared_secret=secret,
        triggered_at=fresh_ts,
        db=db_session,
    )
    assert res1["status"] == "processed"

    # Second delivery with SAME webhook_id even after clearing cache MUST still be ignored via DB
    from app.core.redis import get_cache
    cache = await get_cache()
    if hasattr(cache, "_store"):
        cache._store.clear()

    res2 = await ShopifyWebhookHandler.process_webhook(
        topic="orders/create",
        shop_domain="dur-shop.myshopify.com",
        raw_body=body,
        hmac_header=sig,
        webhook_id="wh-db-1",
        shared_secret=secret,
        triggered_at=fresh_ts,
        db=db_session,
    )
    assert res2["status"] == "ignored"
    assert res2["reason"] == "replay_detected"


def test_shopify_score_products_variants_and_budget():
    from app.schemas.shopify import ShopifyProduct, ShopifyProductVariant
    from app.services.shopify.client import ShopifyClient

    sample = [
        ShopifyProduct(
            id="p1",
            title="Heritage Oxford Shirt",
            description="Organic combed cotton shirt",
            vendor="Kora Apparel",
            product_type="Shirts",
            tags=["apparel", "cotton"],
            variants=[
                ShopifyProductVariant(id="v1", title="Medium / Forest Green", price="68.00", sku="KORA-M-GRN", inventory_quantity=7, available=True),
                ShopifyProductVariant(id="v2", title="Large / Midnight Navy", price="68.00", sku="KORA-L-NVY", inventory_quantity=4, available=True),
            ],
            source="shopify_admin_api",
        ),
        ShopifyProduct(
            id="p2",
            title="Alpine Shell Jacket",
            description="3-layer stormproof jacket",
            vendor="Kora Apparel",
            product_type="Outerwear",
            tags=["jacket", "waterproof"],
            variants=[
                ShopifyProductVariant(id="v3", title="Medium / Ember Slate", price="240.00", sku="KORA-JKT-M", inventory_quantity=3, available=True),
            ],
            source="shopify_admin_api",
        ),
    ]

    variant_matches = ShopifyClient._score_products(sample, "Forest Green Medium")
    assert len(variant_matches) >= 1
    assert variant_matches[0].id == "p1"

    budget_matches = ShopifyClient._score_products(sample, "apparel under $100")
    assert len(budget_matches) == 1
    assert budget_matches[0].id == "p1"

