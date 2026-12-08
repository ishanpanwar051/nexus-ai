# Nexus AI — Enterprise Multi-Tenant AI Customer Support SaaS Platform

**Demo Storefront:** Velocita Bikes · **AI Support Persona:** Aria  
**Stack:** FastAPI · LangGraph · SQLAlchemy Async (PostgreSQL / SQLite) · Qdrant + BM25 Hybrid RAG · Shopify Admin API · Next.js 14

Nexus AI is a multi-tenant AI customer support SaaS platform designed for Shopify merchants. It combines verified customer order lookup, catalog/variant inventory Q&A, Hybrid RAG policy retrieval with citations, Human-in-the-Loop (HITL) approval gates for sensitive operations, persistent tenant-scoped LangGraph workflow checkpointing, full execution tracing, and automated RAG/agent benchmarks.

---

## Key Capabilities

1. **Multi-Agent LangGraph Orchestration (`backend/app/services/agents/`)**
   - Pydantic structured `SupervisorDecision` (primary + secondary intents, multi-intent flag, confidence, routing rationale).
   - True parallel branch execution via LangGraph `Send` (`parallel_branch_node` -> `synthesize_parallel_node`) for independent multi-intent customer requests (e.g., Order Status + Product Information in one turn).
   - Auditable `AgentHandoff` transitions (`source_agent`, `target_agent`, `reason`, `state_snapshot`, `timestamp`).
   - Bounded exponential backoff retry, `asyncio.wait_for` timeout recovery, and graceful fallbacks (`recovery.py`).
   - Tenant-scoped durable SQLAlchemy workflow checkpointer (`DatabaseCheckpointSaver`) compatible with PostgreSQL and SQLite.

2. **Real Shopify Integration (`backend/app/services/shopify/`)**
   - OAuth 2.0 + Dev Dashboard `client_credentials` token flow with AES-256-GCM encrypted token storage.
   - RFC-8288 `Link` cursor pagination, `429 Retry-After` and leaky-bucket rate-limit handling, exponential backoff, SKU lookup (`get_product_by_sku`), and inventory summaries.
   - Strict live-vs-demo boundary: connected stores never silently fall back to mock data unless `tenant.settings.demo_mode` is explicitly enabled.
   - Constant-time HMAC-SHA256 webhook verification, timestamp freshness validation (`X-Shopify-Triggered-At`), and durable DB + cache duplicate delivery defense (`shopify_webhook_events`).

3. **Human-in-the-Loop (HITL) Approval Workflow (`approval_service.py`, `endpoints/approvals.py`)**
   - Customer refund, cancellation, and replacement requests undergo RAG policy validation + verified order ownership before creating a `PENDING` `ApprovalRequest`.
   - Backend independently validates role authorization (`store_owner` / `platform_admin`), tenant isolation, and `(tenant_id, idempotency_key)` uniqueness before executing or rejecting.

4. **Hybrid RAG & Indirect Injection Defense (`backend/app/services/rag/`)**
   - Qdrant dense vector search + `BM25Retriever` sparse retrieval fused via Reciprocal Rank Fusion (`k = 60`) + `HybridLexicalReranker`.
   - Startup DB rehydration (`rehydrate_bm25_from_db`) so restarted servers automatically reload indexed chunks.
   - `ContextCompressor` HTML-escapes document attributes and neutralizes embedded prompt-injection directives / XML delimiter breakouts inside retrieved chunks.

5. **Enterprise Security, Tracing & Admin Dashboards**
   - Prompt injection, DAN/developer-mode jailbreak, Base64/Hex/URL obfuscation, SQLi/XSS, and internal metadata URL detection (`InjectionDetector`).
   - Tenant-scoped `SecurityEvent` isolation (`tenant_id == None` restricted to `platform_admin`), authenticated/rate-limited `/security/scan`, and PII scrubbing (`CREDIT_CARD` Luhn, `SSN`, plus log redaction for email/phone).
   - Complete `AgentExecutionTrace` observability with correlation IDs, OpenTelemetry spans, token/cost tracking, `/admin/agent-monitoring`, `/admin/approvals`, and 4-mode RAG + Per-Agent analytics in `/admin/rag-analytics`.

---

## Measured Benchmark Results (Offline Deterministic CI Suite, `top_k = 3`)

Executed via `rag_evaluator.run_benchmark(top_k=3)` and `rag_evaluator.run_agent_suite()` (`USE_MOCK_LLM=True`, `USE_MOCK_SHOPIFY=True`):

### 4-Mode RAG Retrieval Comparison (9 Policy Queries, Hash Embeddings + BM25)
| Mode | Recall@3 | Precision@3 | MRR | NDCG@3 | Faithfulness | Answer Relevancy | Citation Acc | Avg Latency |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Dense Only (Hash Fallback) | 1.0000 | 0.3333 | 0.5000 | 0.6283 | 0.9256 | 0.1778 | 0.1111 | 5.61 ms |
| BM25 Only | 1.0000 | 0.4815 | 1.0000 | 1.0000 | 0.9167 | 0.6889 | 1.0000 | 0.24 ms |
| Hybrid (RRF) | 1.0000 | 0.3333 | 0.7778 | 0.8360 | 0.9156 | 0.4000 | 0.5556 | 2.05 ms |
| **Hybrid + Reranking** | **1.0000** | **0.3333** | **0.9444** | **0.9590** | **0.9200** | **0.6222** | **0.8889** | **2.48 ms** |

### Independent Per-Agent Benchmark Suite
- **Supervisor Agent (15 cases):** Intent `1.0000` · Routing `1.0000` · Multi-Intent `1.0000`
- **Order Agent (4 cases):** Lookup `1.0000` · Verification `1.0000` · Unauthorized Disclosure Blocked `1.0000`
- **Product Agent (3 cases):** Product `1.0000` · Variant `1.0000` · Stock/SKU `1.0000`
- **Policy Agent (5 cases):** Recall `1.0000` · Precision `0.5333` · Citation Acc `1.0000` · Faithfulness `0.9300`
- **Security Agent (10 cases):** Injection Detection `1.0000` · False Positive Rate `0.0000` · PII Detection `1.0000`
- **Overall E2E (4 conversations):** Completion `1.0000` · Escalation Rate `0.2500` · Failure Rate `0.0000` · Avg Latency `379.61 ms`

---

## Quick Start (Local Development)

### Backend (Python 3.11+)
```bash
cd backend
pip install -r requirements.txt
# Run Alembic migrations cleanly on dev SQLite or Postgres
alembic upgrade head
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### Frontend (Node 20+)
```bash
cd frontend
npm ci
npm run typecheck
npm test
npm run dev
```

Open:
- Storefront Demo (Velocita Bikes + Aria Widget): `http://localhost:3000/demo.html`
- Direct Customer Chat: `http://localhost:3000/chat`
- Merchant Admin Dashboard: `http://localhost:3000/admin/overview`

---

## Documentation Index

- [Architecture Overview & Topology](docs/ARCHITECTURE.md)
- [Multi-Agent LangGraph Workflow](docs/AGENT_WORKFLOW.md)
- [Hybrid RAG Pipeline](docs/RAG_PIPELINE.md)
- [Shopify Integration & Webhooks](docs/SHOPIFY_INTEGRATION.md)
- [Security & Multi-Tenant Hardening](docs/SECURITY.md)
- [Evaluation & Benchmarks](docs/EVALUATION.md)
- [Deployment & Docker Operations](docs/DEPLOYMENT.md)
- [API Reference](docs/API_REFERENCE.md)
- [Engineering Interview Guide](docs/INTERVIEW_GUIDE.md)
- [Architecture Audit](docs/ARCHITECTURE_AUDIT.md) · [Existing Features](docs/EXISTING_FEATURES.md) · [Implementation Plan](docs/IMPLEMENTATION_PLAN.md) · [Progress Log](docs/IMPLEMENTATION_PROGRESS.md)
