# Nexus AI — Existing Features Inventory

This document catalogs every verified, working feature present in the repository at the start of the upgrade (baseline: 46 passing backend tests, clean 17-route Next.js production build).

---

## 1. Backend Core & Infrastructure
- **FastAPI Application (`backend/app/main.py`):** Lifespan DB table initialization, startup BM25/in-memory Qdrant rehydration, CORS middleware, correlation ID & request timing headers, `/health` & `/api/v1/health`.
- **Configuration (`backend/app/core/config.py`):** Pydantic `Settings` supporting PostgreSQL/SQLite, Redis, Qdrant, OpenAI/Gemini/OpenAI-compatible LLMs, Shopify OAuth/Dev Dashboard, JWT, AES-256-GCM encryption keys, CORS, and telemetry flags.
- **Database (`backend/app/core/database.py`):** Async SQLAlchemy 2.0 (`AsyncSessionFactory`), `TenantScopedMixin`, `TimestampMixin`, `UUIDMixin`, and ContextVar `current_tenant_id`.
- **Security Core (`backend/app/core/security.py`):** Argon2id password hashing, HS256 JWT access/refresh tokens, SHA-256 hashed `RefreshToken` table, and AES-256-GCM symmetric encryption.
- **Logging & Telemetry (`backend/app/core/logging.py`, `telemetry.py`):** `structlog` JSON logging with `correlation_id_ctx` / `tenant_id_ctx` and OpenTelemetry counters/histograms.

## 2. Database Models (`backend/app/models/`)
- `Tenant`: Multi-tenant store settings JSON, slug, plan tier, active status.
- `User`, `RefreshToken`: Role-based user accounts (`store_owner`, `staff`, `platform_admin`, `customer`) and revocable refresh tokens.
- `ShopifyStore`: Tenant-scoped Shopify domain, AES-256-GCM encrypted access token (`access_token_enc`), granted scopes, webhook secret, active flag.
- `KnowledgeDocument`, `DocumentChunk`: Uploaded policy/FAQ documents, status, metadata, chunk index, and vector IDs.
- `Conversation`, `Message`: Customer sessions, sender role, redacted content, `_citations_json`, `_metadata_json`, and `latency_ms`.
- `SupportTicket`: Escalated conversations with priority, status, assignee, summary, and resolution notes.
- `AuditLog`, `SecurityEvent`: Security audit actions and blocked prompt injection/PII/access violation events.

## 3. Multi-Agent System (`backend/app/services/agents/`)
- **Workflow Graph (`workflow.py`):** LangGraph `StateGraph(AgentState)` with `MemorySaver`, `iteration_count` cap (4), and escalation fallback below `0.40` confidence.
- **Security Guardrails (`security_agent.py`, `injection_detector.py`, `pii_scrubber.py`):** Input injection regex/heuristic scanning and output Luhn card/SSN PII redaction.
- **Supervisor & Domain Agents (`supervisor.py`, `specialized.py`):** Intent routing across `ORDER_SUPPORT`, `PRODUCT_INFO`, `SHIPPING`, `RETURN_REFUND`, `POLICY`, `GENERAL`, and `HUMAN_ESCALATION`, integrated with async `LLMClient` (`gemini-3.5-flash-lite` / OpenAI / mock fallback).

## 4. Hybrid RAG Pipeline (`backend/app/services/rag/`)
- **Document Ingestion (`parsers.py`, `chunking.py`):** PDF, DOCX, TXT, and HTML text extraction and overlapping sentence-aware chunking.
- **Retrieval & Ranking (`embeddings.py`, `vector_store.py`, `bm25_retriever.py`, `hybrid.py`, `reranker.py`):** Dense Qdrant search (`gemini-embedding-001` 1536-dim or deterministic hash fallback), BM25 sparse index (`rehydrate_bm25_from_db`), Reciprocal Rank Fusion, and `HybridLexicalReranker` (`CrossEncoderReranker` alias).
- **Query Rewriting & Compression (`query_rewriter.py`, `compression.py`):** Query variant expansion and compressed context formatting with document citations; dev-only Velocita Bikes policy seeding (`demo_seed.py`).

## 5. Shopify Integration (`backend/app/services/shopify/`)
- **OAuth & Client Credentials (`oauth.py`, `shopify.py`):** Install URL generation, HMAC-verified callback, Dev Dashboard `client_credentials` connect flow (`POST /api/v1/shopify/connect`), and connection status (`GET /api/v1/shopify/status`).
- **Storefront & Admin Data (`client.py`, `mock_provider.py`):** Async lookup for products (variants/options/images), orders, fulfillments/tracking, customer verification (`email` + `phone_last4`), and deterministic Velocita Bikes mock catalog (11 products, 4 orders `#1001`–`#1004`).
- **Webhooks (`webhooks.py`):** HMAC-SHA256 verification and tenant-scoped handling for `orders/create`, `orders/updated`, `products/update`, and `app/uninstalled`.

## 6. API Endpoints (`backend/app/api/v1/endpoints/`)
- `/auth`: register, login, refresh, logout, `/me`
- `/tenants`: profile read/update, API key management
- `/knowledge`: document upload, list, delete, re-index, `/search`
- `/shopify`: install, callback, connect, status, products, orders, webhooks
- `/conversations`: create session, send customer message, list/get conversations
- `/tickets`: list, get, update/resolve escalated support tickets
- `/security`: `/scan`, `/events`, `/audit-logs`
- `/analytics`: `/overview`, `/evaluate-rag`

## 7. Frontend Application (`frontend/`)
- **Public & Shopper Routes:** Landing page (`/`), auth (`/login`, `/register`), interactive `/chat`, embeddable `/widget.js`, and 8-product interactive `/demo.html` Velocita Bikes storefront.
- **Merchant Admin Portal (`/admin/*`):** `overview`, `conversations`, `tickets`, `knowledge`, `products`, `orders`, `rag-analytics`, `security`, `agent-config`, and `settings` (Shopify store connection + copyable embed snippet).
- **UI Components:** `MarkdownContent.tsx` XSS-safe markdown renderer, agent/confidence/latency badges, and Playwright/live demo verification tested prior to upgrade.
