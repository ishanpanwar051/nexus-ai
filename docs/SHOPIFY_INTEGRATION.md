# Nexus AI — Real Shopify Integration & Webhooks

## 1. Authentication & Tenant-Scoped Connections (`oauth.py`, `endpoints/shopify.py`)

- **Authorization Code OAuth:** `GET /api/v1/shopify/authorize` generates nonce-protected install redirects; `GET /api/v1/shopify/callback` validates Shopify query HMAC signatures and state nonces before storing encrypted offline tokens.
- **Dev Dashboard Client Credentials:** `POST /api/v1/shopify/connect` supports custom/organization Dev Dashboard Shopify apps directly using `client_credentials`.
- **Encryption:** Access tokens are encrypted via AES-256-GCM (`encrypt_secret`) into `ShopifyStore.access_token_enc` and decrypted strictly server-side per request.

## 2. API Hardening & Data Integrity (`client.py`)

- **Supported API Version:** Shopify Admin REST API `2025-01`.
- **Cursor Pagination:** `_fetch_all_live_products()` parses RFC-8288 `Link` (`rel="next"`) headers across pages (up to `MAX_PAGES=5`) without dropping `page_info` cursors.
- **Rate-Limit & Retry Policy:** `_request_with_backoff()` honors `429 Retry-After` delays, monitors `X-Shopify-Shop-Api-Call-Limit` saturation headers, enforces 10s request timeouts, and retries transient `5xx`/network faults with exponential backoff.
- **SKU & Inventory Retrieval:** `get_product_by_sku()` and `get_inventory_summary()` match SKUs case-insensitively and report verified stock availability across product variants.
- **Strict Live-vs-Mock Policy:** Once a tenant has an active connected `ShopifyStore`, **Nexus AI never falls back silently to `mock_shopify`** unless the merchant explicitly enables `demo_mode: true` in `tenant.settings`. Upstream outages raise structured errors rather than inventing orders or prices.

## 3. Order Ownership Verification Gate

Before disclosing fulfillment tracking or creating a refund/cancellation HITL proposal, `verify_and_get_order()` verifies the customer's **Order Number** plus either **email address** or **phone last 4 digits** against Shopify order records.

## 4. Webhook Security & Idempotency (`webhooks.py`, `models/shopify_webhook.py`)

Every webhook hitting `POST /api/v1/shopify/webhooks` enforces:
1. Constant-time `X-Shopify-Hmac-SHA256` signature check (`hmac.compare_digest`) using tenant webhook secret (or app secret fallback).
2. Replay timestamp tolerance (`X-Shopify-Triggered-At` <= 15 minutes).
3. Two-tier deduplication: Redis/memory cache + unique DB constraint `(webhook_id, shop_domain)` in `shopify_webhook_events`.
4. Automatic store deactivation when receiving verified `app/uninstalled` webhooks.
