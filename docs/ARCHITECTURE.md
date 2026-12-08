# Nexus AI — System Architecture

## 1. High-Level Topology

Nexus AI uses a modular multi-tenant SaaS architecture separating public storefront channels, authenticated merchant dashboards, stateful LangGraph orchestration, Hybrid RAG retrieval, and external Shopify commerce integrations.

```mermaid
flowchart LR
    Shopper["Shopper Browser (/demo.html, /widget.js, /chat)"] --> API["FastAPI API Gateway (/api/v1)"]
    Merchant["Merchant Portal (/admin/* Next.js 14)"] --> API

    API --> Auth["Auth & RBAC (Argon2id + HS256 JWT + RefreshToken)"]
    API --> TenantCtx["Tenant Resolution & Scoping (ContextVar + tenant_id Filters)"]
    API --> Orch["LangGraph Multi-Agent Workflow"]
    API --> Approvals["HITL Approval Service (/api/v1/approvals)"]
    API --> Eval["RAG & Agent Evaluation Engine (/api/v1/analytics)"]

    Orch --> Checkpointer["DatabaseCheckpointSaver (workflow_checkpoints)"]
    Orch --> RAG["Hybrid RAG (Qdrant Dense + BM25 + RRF + Reranker)"]
    Orch --> Shopify["ShopifyClient (REST Admin API + Webhooks)"]
    Orch --> Trace["AgentExecutionTrace & OTel / Structlog"]

    subgraph Persistence
        DB[("PostgreSQL 16 / SQLite Async")]
        Redis[("Redis 7 Cache & Rate Limiter")]
        Qdrant[("Qdrant Vector Store")]
    end

    Checkpointer --> DB
    Approvals --> DB
    Trace --> DB
    Eval --> DB
    RAG --> Qdrant
    API --> Redis
```

## 2. Core Subsystems

| Layer | Directory | Responsibility |
| --- | --- | --- |
| API Routers | `backend/app/api/v1/endpoints/` | REST controllers with Pydantic validation, RBAC, tenant scoping, rate limiting |
| Multi-Agent Orchestrator | `backend/app/services/agents/` | Security guardrails, structured supervisor, parallel branches, recovery, DB checkpointer |
| Hybrid RAG | `backend/app/services/rag/` | Document parsing, semantic chunking, dense/sparse retrieval, RRF, reranking, XML sanitization |
| Shopify Integration | `backend/app/services/shopify/` | OAuth 2.0 / Dev Dashboard connect, cursor pagination, backoff, SKU lookup, HMAC webhooks |
| Security Services | `backend/app/services/security/` | Prompt injection & obfuscation scanning, PII scrubbing/log redaction, rate limiter, audit logger |
| Evaluation & Analytics | `backend/app/services/{evaluation,analytics}/` | 4-mode RAG benchmark, independent per-agent suites, KPI aggregation, execution traces |
| Data Models & Migrations | `backend/app/models/`, `backend/alembic/` | 14 SQLAlchemy async models with composite tenant indexes & tracked Alembic schema |
| Frontend SaaS Portal | `frontend/src/app/`, `frontend/public/` | Storefront widget, `/demo.html`, `/chat`, `/admin/*` management & monitoring UI |
