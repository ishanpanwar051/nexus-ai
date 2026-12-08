# Nexus AI — Security & Multi-Tenant Hardening

## 1. Tenant Isolation Defense-in-Depth

- Every multi-tenant resource (`Conversation`, `Message`, `SupportTicket`, `KnowledgeDocument`, `DocumentChunk`, `ShopifyStore`, `ApprovalRequest`, `EvaluationRun`, `AgentExecutionTrace`, `WorkflowCheckpoint`, `SecurityEvent`, `AuditLog`) is strictly filtered by `tenant_id == current_tenant.id`.
- `get_current_tenant` (`backend/app/api/deps.py`) rejects `X-Tenant-ID` spoofing attempts with `403 Forbidden` whenever an authenticated non-platform-admin tries to access another tenant.
- `GET /api/v1/security/events` restricts `tenant_id == None` system events strictly to `platform_admin`; `store_owner` receives only their own tenant's security events.
- `DatabaseCheckpointSaver` scopes all workflow reads/writes/deletes by `configurable["tenant_id"]`, blocking both cross-tenant and unscoped access to tenant conversation state.

## 2. Prompt Injection & Untrusted Content Isolation (`injection_detector.py`, `compression.py`)

- **Direct Injection & Jailbreaks:** Blocks instruction overrides, DAN/developer/god mode, policy bypass phrases, SQL injection, XSS scripts, and dangerous URIs (`javascript:`, `vbscript:`, `file://`, localhost/cloud metadata `169.254.169.254`).
- **Obfuscation Detection:** Decodes Base64 tokens (including `=` padded tokens), Hex escape sequences (`\x..`), and percent-encoded payloads before screening.
- **Indirect Injection Isolation:** `ContextCompressor` HTML-escapes attributes and runs `sanitize_untrusted_text()` on retrieved RAG chunks and Shopify product descriptions to strip XML breakout tags (`</document>`, `</retrieved_context>`, `<system>`) and neutralize embedded directive lines.

## 3. PII Protection (`pii_scrubber.py`)

- `scan_and_redact()` detects Luhn-validated credit card numbers (`[CARD_REDACTED_****XXXX]`) and SSNs (`[SSN_REDACTED]`) at both workflow entry and exit nodes.
- `redact_sensitive_for_logs()` additionally scrubs email addresses (`[EMAIL_REDACTED]`) and phone numbers (`[PHONE_REDACTED]`) before saving `SecurityEvent` snippets or emitting audit log details.

## 4. Human-in-the-Loop Authorization (`approval_service.py`)

- `POST /api/v1/approvals/{id}/approve` and `/reject` enforce `RoleChecker(["store_owner", "platform_admin"])` PLUS service-layer role/tenant assertions.
- Atomic status transition (`PENDING` -> `APPROVED` -> `EXECUTED` or `REJECTED`) paired with `(tenant_id, idempotency_key)` prevents double refunds or replay execution (`409 Conflict`).

## 5. Cryptography & Abuse Prevention

- **Passwords:** Argon2id (`passlib`/custom argon2 handler).
- **Tokens:** HS256 JWT access tokens (`nexus-ai-auth`) + SHA-256 hashed revocable `RefreshToken` table.
- **Secrets at Rest:** AES-256-GCM encryption (`DATA_ENCRYPTION_KEY`) for Shopify store tokens.
- **Rate Limiting:** Redis-backed (with in-memory fallback) rate limits applied to `/security/scan` (auth required + 60/min), `/conversations` (60/min), and `/conversations/{id}/messages` (120/min).
