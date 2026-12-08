# Nexus AI — API Reference (`/api/v1`)

All endpoints return standardized `ApiResponse[T]` or `PaginatedResponse[T]` envelopes and enforce tenant isolation via JWT claims (`get_current_tenant`) or public storefront resolution (`get_customer_tenant`).

## Authentication (`/api/v1/auth`)
- `POST /auth/register` — Register merchant store owner + provision Tenant
- `POST /auth/login` — Authenticate via email/password, return access + refresh JWTs
- `POST /auth/refresh` — Rotate refresh token (with reuse detection revocation)
- `POST /auth/logout` — Revoke active refresh token
- `GET /auth/me` — Fetch current user profile

## Tenants (`/api/v1/tenants`)
- `GET /tenants/current` — Get tenant profile & persisted assistant settings
- `PATCH /tenants/current` — Update tenant settings (`bot_tone`, `confidence_threshold`, `demo_mode`, `sensitive_actions`, etc.)

## Conversations & Multi-Agent Chat (`/api/v1/conversations`)
- `POST /conversations` — Initialize shopper session (rate-limited `60/min`)
- `GET /conversations/{id}` — Retrieve tenant-scoped conversation transcript
- `POST /conversations/{id}/messages` — Run LangGraph multi-agent pipeline (rate-limited `120/min`), persist message, `ApprovalRequest` if required, `SecurityEvent` if blocked, and `AgentExecutionTrace`
- `POST /conversations/{id}/feedback` — Record CSAT rating (1–5) and resolve
- `GET /conversations` — Paginated conversation list (staff/owner)

## Human-in-the-Loop Approvals (`/api/v1/approvals`)
- `GET /approvals?status=PENDING` — List tenant-scoped approval requests
- `POST /approvals` — Create idempotent approval request (`idempotency_key`)
- `GET /approvals/{id}` — Inspect approval payload, RAG policy validation & audit trail
- `POST /approvals/{id}/approve` — Authorize & execute (`store_owner`/`platform_admin` only; returns `409` on duplicate)
- `POST /approvals/{id}/reject` — Reject with mandatory reason (`store_owner`/`platform_admin` only)

## Knowledge Base & Hybrid RAG (`/api/v1/knowledge`)
- `POST /knowledge/upload` — Ingest PDF/DOCX/TXT/HTML/CSV into Qdrant + BM25
- `GET /knowledge/documents` — List uploaded documents
- `DELETE /knowledge/documents/{id}` — Delete document, chunks, Qdrant vectors, and BM25 index
- `GET /knowledge/search?q=...` — Execute Hybrid RAG query directly

## Shopify Integration (`/api/v1/shopify`)
- `GET /shopify/status` — Inspect store connection state & live/mock mode
- `POST /shopify/connect` — Connect Shopify Dev Dashboard app (`client_credentials`)
- `GET /shopify/authorize` & `GET /shopify/callback` — Browser OAuth flow with HMAC verification
- `GET /shopify/products?q=...` — Paginated live Shopify catalog or authorized demo catalog
- `POST /shopify/orders/verify` — Order verification via email or phone last 4
- `POST /shopify/webhooks` — HMAC, timestamp, and durable DB duplicate-checked webhook handler

## Security Guardrails (`/api/v1/security`)
- `POST /security/scan` — Authenticated, rate-limited prompt-injection & PII scanner
- `GET /security/events` — Strictly tenant-scoped threat logs (`tenant_id == None` visible only to `platform_admin`)

## Analytics, Tracing & Evaluation (`/api/v1/analytics`)
- `GET /analytics/overview` — Conversation KPIs, latency, CSAT, and latest persisted RAG/agent evaluations
- `POST /analytics/evaluate-rag?top_k=3` — Execute & persist 4-mode RAG benchmark (`dense_only`, `bm25_only`, `hybrid`, `hybrid_rerank`)
- `POST /analytics/evaluate-agents` — Execute & persist independent per-agent benchmark suite
- `GET /analytics/evaluations` — Historical persisted `EvaluationRun` comparisons
- `GET /analytics/traces` & `GET /analytics/traces/{id}` — Per-conversation execution traces, step latencies, handoffs, tokens, and cost

## Support Tickets (`/api/v1/tickets`)
- `GET /tickets` · `PATCH /tickets/{id}` — Manage escalated support tickets
