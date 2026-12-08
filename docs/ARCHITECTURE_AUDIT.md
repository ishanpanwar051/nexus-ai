# Nexus AI — Architecture Audit

**Storefront Persona:** Velocita Bikes / AI Assistant Aria  
**Audit Scope:** Full inspection of backend (`app/`, `alembic/`, `tests/`), frontend (`src/`, `public/`), Docker, CI/CD, and documentation.  
**Baseline Verification Status:** 46 backend tests passing (`USE_MOCK_LLM=True`, `USE_MOCK_SHOPIFY=True`), Next.js frontend builds cleanly (17 routes).

---

## 1. Current Architecture Overview

Nexus AI is a multi-tenant AI Customer Support SaaS platform built with:

- **Backend:** FastAPI + SQLAlchemy Async (`aiosqlite` for dev/tests, `asyncpg` + PostgreSQL 16 for production), Redis 7 caching/rate limiting with in-memory fallback (`RedisClientWrapper`), OpenTelemetry metrics (`init_telemetry`), and `structlog` JSON logging (`correlation_id_ctx`, `tenant_id_ctx`).
- **Orchestration:** LangGraph `StateGraph(AgentState)` (`backend/app/services/agents/workflow.py`) coordinating `SecurityValidationAgent`, `SupervisorAgent`, and specialized domain agents (`OrderSupportAgent`, `ProductInfoAgent`, `ShippingTrackingAgent`, `ReturnRefundAgent`, `GeneralInquiryAgent`, `PolicyRetrievalAgent`).
- **Hybrid RAG Pipeline:** PDF/DOCX/TXT/HTML parsing (`parsers.py`), overlapping chunking (`chunking.py`), Gemini/OpenAI async embeddings (`embeddings.py`, 1536 dims), Qdrant dense vector retrieval (`vector_store.py`, in-memory or server), `BM25Retriever` sparse retrieval (`bm25_retriever.py`) with startup DB rehydration (`rehydrate_bm25_from_db`), Reciprocal Rank Fusion (`hybrid.py`), lexical/cross-encoder reranking (`reranker.py`), and citation-formatted context compression (`compression.py`).
- **Shopify Integration:** OAuth 2.0 & Dev Dashboard `client_credentials` token acquisition (`oauth.py`), AES-256-GCM encrypted token storage in `ShopifyStore.access_token_enc` (`shopify.py`), async Shopify REST client (`client.py`), HMAC-verified webhooks (`webhooks.py`), and `mock_provider.py` (11 Velocita Bikes products, orders `#1001`–`#1004`).
- **Frontend:** Next.js 14.2.3 App Router (`frontend/src/app/`) with landing page, login/register, shopper `/chat`, embeddable `/widget.js` + `/demo.html` storefront, and `/admin/*` merchant portal.

---

## 2. Strengths Observed

1. **Clean Separation of Concerns:** API routes delegate cleanly to services (`AuthService`, `ConversationService`, `RAGService`, `AnalyticsService`, `ShopifyClient`).
2. **Real Cryptography & Auth Foundations:** Argon2id password hashing, HS256 JWT tokens (`nexus-ai-auth`), refresh token persistence (`RefreshToken`), and AES-256-GCM token encryption (`backend/app/core/security.py`).
3. **Graceful Local Development Mode:** In-memory Qdrant, in-memory Redis fallback, `rehydrate_bm25_from_db()` on FastAPI startup, deterministic mock mode for CI/testing (`USE_MOCK_LLM`, `USE_MOCK_SHOPIFY`), and live Gemini + Shopify credential support via `backend/.env`.
4. **Resilient RAG Core:** True Hybrid RRF (dense + sparse BM25) with query rewriting (`query_rewriter.py`) and citation tracking persisted on `Message._citations_json`.

---

## 3. Identified Gaps, Vulnerabilities & Blockers

### A. Multi-Agent Orchestration Gaps
1. **Single-Intent String Routing:** `SupervisorAgent.classify_intent()` returns only a plain intent string without a Pydantic structured output schema (no confidence score, routing rationale, secondary intents, or multi-intent flag).
2. **No Parallel Branch Execution:** Independent queries (e.g., *"Where is my order #1001 and does the Corsa Pro come in Matte Black?"*) cannot run Order and Product agents concurrently and synthesize their outputs.
3. **No Structured Agent Handoffs:** Agent transitions lack auditable handoff metadata (`source_agent`, `target_agent`, `reason`, `state_snapshot`, `timestamp`).
4. **Ephemeral Checkpointer:** `workflow.py` uses `MemorySaver()`, losing all LangGraph workflow state on server restarts or worker scaling, with no tenant ownership enforcement at the checkpoint layer.
5. **Limited Failure Recovery:** Nodes lack configurable retry policies with exponential backoff, per-node/tool timeouts (`asyncio.wait_for`), and graceful fallback recovery when external LLM or Shopify APIs fail transiently.

### B. Shopify Integration Gaps
1. **Silent Mock Fallback Risk:** `ShopifyClient` currently falls back to `mock_shopify` on live exceptions even when a real store is connected, risking fabricated/demo product or order data for live merchants.
2. **Missing Pagination & Rate-Limit Backoff:** Product/order calls fetch `limit=50` without following Shopify `Link` pagination headers or honoring `429 Retry-After` / `X-Shopify-Shop-Api-Call-Limit` headers with exponential backoff.
3. **Missing Dedicated SKU / Inventory Lookup:** No dedicated normalized helper for exact SKU search and multi-location inventory retrieval.
4. **Webhook Replay & Idempotency Persistence:** `webhooks.py` needs persistent/durable duplicate delivery protection and replay timestamp checks across restarts.

### C. Missing Human-in-the-Loop (HITL) Approval System
1. **No Approval Model or Gate:** Requests for refunds, order cancellations, or replacements have no `ApprovalRequest` DB table, no backend policy + authorization gate, and no idempotency protection.
2. **No Approval Workflow Endpoints or Dashboard UI:** Merchants cannot review, approve, or reject pending sensitive actions from `/admin/approvals`.

### D. Security Weaknesses
1. **Cross-Tenant `SecurityEvent` Leak:** `GET /api/v1/security/events` (`backend/app/api/v1/endpoints/security.py`) filters `(SecurityEvent.tenant_id == current_tenant.id) | (SecurityEvent.tenant_id == None)` for `store_owner`, allowing tenants to view unscoped/global events. Only `platform_admin` should see null-tenant system events.
2. **Unauthenticated & Unthrottled Scan Endpoint:** `POST /api/v1/security/scan` accepts arbitrary requests without authentication or rate limiting.
3. **Unthrottled Public Chat Endpoints:** `POST /api/v1/conversations` and `POST /api/v1/conversations/{id}/messages` lack rate limiting per IP/tenant.
4. **Indirect Prompt Injection via Retrieved Context:** `ContextCompressor.compress()` (`backend/app/services/rag/compression.py`) interpolates `doc_title` and `chunk_body` directly inside `<document ...>...</document>` without escaping `</document>` delimiters or stripping/isolating embedded prompt instructions inside ingested files.
5. **PII Over-Logging Risk:** `PiiScrubber` targets Luhn card numbers and SSNs, leaving raw emails and phone numbers unredacted in logs or untrusted tool outputs if logged directly.

### E. Missing Evaluation, Observability & Database Hardening
1. **Evaluation Limitations:** `RAGEvaluator` only compares two modes and lacks NDCG@K, Answer Relevancy, Faithfulness verification, 4-mode RAG comparison (Dense, BM25, Hybrid, Hybrid+Rerank), independent per-agent suites (Supervisor, Order, Product, Policy, Security), and DB persistence (`EvaluationRun`).
2. **Execution Trace Persistence Missing:** No `AgentExecutionTrace` DB table recording agent sequence, start/end duration, tool calls/failures, LLM model/tokens, estimated cost, retries, confidence, or `/admin/agent-monitoring` UI. `LLMClient` does not yet extract token usage metadata from OpenAI/Gemini responses.
3. **Empty Alembic Migrations (`backend/alembic/versions/`):** Database schema depends on `Base.metadata.create_all`; production schema evolution lacks tracked Alembic migration scripts and composite tenant-scoped indexes.
4. **Frontend Hardcoded Fallbacks & Missing Tests:** `tickets`, `security` (also triggering React hydration mismatch on dynamic timestamps), `orders`, and `agent-config` contain static fallback arrays or unsaved defaults; no frontend ESLint or Vitest component tests exist yet.
