# Nexus AI — System Architecture Document

## 1. Executive Summary

Nexus AI is an enterprise-grade, multi-tenant AI customer support SaaS platform tailored specifically for Shopify e-commerce merchants. The platform bridges autonomous multi-agent orchestration (via LangGraph) and verified e-commerce store operations (Shopify Admin API + hybrid RAG) while strictly enforcing multi-tenant isolation, cryptographic verification, and AI safety guardrails.

The core design philosophy is: **Never fabricate customer or order data. Ground all answers in retrieved, authorized knowledge and verified Shopify records.**

---

## 2. High-Level Architecture: Modular Monolith

Nexus AI is designed as a **Modular Monolith**. Rather than introducing distributed network latency, distributed transaction complexities, and microservice operational overhead prematurely, Nexus AI isolates domains using strict module boundaries, dependency injection, and decoupled interfaces.

```mermaid
graph TD
    subgraph ClientLayer ["Client & Ingestion Layer"]
        CustomerUI["Customer Chat Widget (Next.js / Embed)"]
        AdminUI["Merchant Admin Dashboard (Next.js)"]
        ShopifyWebhooks["Shopify Webhook Ingress (HMAC Checked)"]
    end

    subgraph GatewayLayer ["API Gateway & Core Security"]
        APIGateway["FastAPI Gateway / Reverse Proxy"]
        AuthFilter["JWT & Session Filter (Argon2id + RBAC)"]
        TenantContext["Tenant Context Resolver (Thread/Task Local)"]
        SecurityGuardrails["Security & AI Guardrails (PII / Injection / Rate Limit)"]
    end

    subgraph ServiceLayer ["Domain Services (Modular Monolith)"]
        AuthSvc["Authentication Service"]
        TenantSvc["Tenant Management Service"]
        ConvSvc["Conversation Service"]
        RAGSvc["Advanced RAG Engine"]
        AgentSvc["LangGraph Multi-Agent Orchestrator"]
        ShopifySvc["Shopify Integration Service"]
        KnowledgeSvc["Knowledge Management Service"]
        TicketSvc["Human Handoff & Escalation Service"]
        EvalSvc["Evaluation & Telemetry Service"]
        JobSvc["Background Ingestion & Async Worker"]
    end

    subgraph StorageLayer ["Persistence & External Storage"]
        PostgresDB[("PostgreSQL 16\nTenant Scoped + RLS")]
        RedisCache[("Redis 7\nCache / Rate Limiting / Token Blacklist")]
        QdrantVector[("Qdrant Vector DB\nTenant Isolated Collections & Namespaces")]
        ShopifyAPI["Shopify GraphQL / REST Admin API"]
    end

    CustomerUI --> APIGateway
    AdminUI --> APIGateway
    ShopifyWebhooks --> APIGateway

    APIGateway --> AuthFilter
    AuthFilter --> TenantContext
    TenantContext --> SecurityGuardrails

    SecurityGuardrails --> ConvSvc
    SecurityGuardrails --> AgentSvc
    SecurityGuardrails --> KnowledgeSvc

    AgentSvc --> RAGSvc
    AgentSvc --> ShopifySvc
    AgentSvc --> TicketSvc
    AgentSvc --> ConvSvc

    KnowledgeSvc --> JobSvc
    JobSvc --> RAGSvc

    RAGSvc --> QdrantVector
    RAGSvc --> PostgresDB
    ShopifySvc --> ShopifyAPI
    ShopifySvc --> PostgresDB
    ConvSvc --> PostgresDB
    AuthSvc --> PostgresDB
    AuthSvc --> RedisCache
    SecurityGuardrails --> RedisCache
```

---

## 3. Core Component Boundaries

| Service Module | Responsibility | Inbound Dependencies | Outbound Dependencies |
| :--- | :--- | :--- | :--- |
| **API Gateway & Middleware** | Request routing, TLS termination, CORS, rate limiting, request correlation IDs (`X-Correlation-ID`), security headers. | Clients, Webhooks | Auth, Security Guardrails |
| **Authentication Service** | User registration, login, logout, Argon2id hashing, JWT access token issuance, rotating refresh tokens in Redis/DB, RBAC enforcement. | API Gateway | Postgres, Redis |
| **Tenant Management Service** | Store registration, tenant provisioning, tenant-level API keys, plan limits, custom branding, domain mapping. | Admin API | Postgres |
| **Conversation Service** | Session lifecycle, message storage, context window trimming, short-term message buffers, conversation search, CSAT feedback. | Agent Service, API | Postgres, Redis |
| **RAG Service** | Multi-format document parsing (PDF, DOCX, TXT, MD, CSV, HTML), semantic chunking, vector embedding, hybrid BM25 + dense retrieval, Reciprocal Rank Fusion (RRF), Cross-Encoder reranking. | Knowledge Service, Agent Service | Qdrant, Postgres |
| **LangGraph Multi-Agent Service**| 8-agent stateful graph (Supervisor, Order Support, Product Info, Shipping, Returns/Refunds, Knowledge, Security, Human Escalation). | API Gateway | RAG, Shopify, Ticket |
| **Shopify Integration Service**| OAuth flow, minimum-scope token management (AES-256-GCM encrypted), webhook HMAC validation, customer identity verification, mock Shopify provider for dev/test. | Agent Service, Webhooks | Shopify API, Postgres |
| **Security & Guardrails** | Heuristic & regex injection filter, semantic jailbreak detection, regex/pattern PII identification and redaction, SSRF prevention, audit logging. | API Gateway, RAG, Agents | Postgres, Redis |
| **Knowledge Management** | Document upload, deduplication (SHA-256), version control, soft/hard deletion, incremental re-indexing. | Admin API | Job Worker, RAG |
| **Human Escalation Service** | Ticket generation, agent assignment, escalation reason tracking, SLA monitoring, agent notes, real-time handoff. | Agent Service, Admin API | Postgres |
| **Evaluation & Analytics** | Real-time Precision@K, Recall@K, MRR, answer faithfulness, hallucination metrics, conversation resolution rate, latency telemetry. | All Services | OpenTelemetry, Postgres |

---

## 4. Multi-Tenant Isolation Strategy

Tenant isolation in Nexus AI is enforced with **defense-in-depth**:

1. **Identity & Context Propagation**:
   - `tenant_id` is never accepted blindly from client request payloads.
   - For store admins and support agents, `tenant_id` is extracted from the cryptographically signed JWT claim.
   - For end-customers interacting via the public chat widget, the request is authenticated via an ephemeral session token bound to a verified `shop_domain` / `store_id` provided during widget initialization and validated on the backend.
   - Context is injected into Python's `contextvars.ContextVar[TenantContext]` at the gateway middleware, ensuring thread/task-local propagation through all service layers.

2. **Database Isolation (PostgreSQL)**:
   - Every multi-tenant table includes a non-nullable `tenant_id UUID REFERENCES tenants(id) ON DELETE CASCADE`.
   - Queries through the ORM/Data Access Layer enforce mandatory tenant filtering via BaseRepository wrappers.
   - PostgreSQL Row-Level Security (RLS) is configured to enforce `tenant_id = current_setting('app.current_tenant_id')` as a defense-in-depth safeguard.

3. **Vector Database Isolation (Qdrant)**:
   - Each tenant has an isolated vector partition using tenant-filtered namespaces within Qdrant payload indexing: `{"tenant_id": "<uuid>"}`.
   - Every vector search query enforces `Filter(must=[FieldCondition(key="tenant_id", match=MatchValue(value=tenant_id))])`.
   - Vector payload metadata contains document IDs and version hashes, preventing cross-tenant vector contamination.

4. **Cache & Redis Isolation**:
   - Every Redis key is namespaced: `tenant:{tenant_id}:{subsystem}:{key}`.

---

## 5. Technology Stack Decisions & Rationale

| Layer | Selected Technology | Architectural Rationale |
| :--- | :--- | :--- |
| **Backend Framework** | Python 3.11 + FastAPI + Pydantic v2 | High-performance asynchronous I/O, native typing with Pydantic v2 validation, seamless LangGraph/LangChain integration, OpenAPI auto-generation. |
| **Multi-Agent Engine** | LangGraph (StateGraph) | Explicit cyclic graph execution, typed state validation, deterministic conditional routing, checkpointing for state recovery and human approval loops. |
| **Relational Database** | PostgreSQL 16 + SQLAlchemy 2.0 (Async) | ACID compliance, JSONB capabilities for flexible e-commerce metadata, row-level security (RLS), mature indexing (B-Tree, GIN). |
| **Vector Database** | Qdrant | Purpose-built vector search engine with first-class payload filtering (crucial for multi-tenant isolation), fast cosine similarity, dense vector indexing, and local in-memory/file fallback for offline unit testing. |
| **Keyword Search** | BM25 (`rank-bm25` / in-memory index) | Exact SKU matching, policy keyword lookup, combined with dense embeddings via Reciprocal Rank Fusion (RRF). |
| **Cache & Task Broker** | Redis 7 | Sub-millisecond latency for token blacklists, session storage, sliding-window rate limiting, and ephemeral agent state. |
| **Frontend Framework** | Next.js 14+ (App Router) + TypeScript + Tailwind CSS | Server-side rendering (SSR), high responsiveness, modular UI components, robust type safety across APIs. |
| **Security & Cryptography** | Argon2id + PyJWT + AES-256-GCM | Resistance to GPU cracking (Argon2id), standard tamper-evident JWTs, zero-leakage token encryption for third-party Shopify OAuth secrets. |

---

## 6. Request Lifecycle Flow

```mermaid
sequenceDiagram
    autonumber
    actor Customer as Customer
    participant GW as API Gateway & Middleware
    participant Guard as Security & Guardrails
    participant Agent as LangGraph Orchestrator
    participant RAG as RAG & Knowledge Service
    participant Shopify as Shopify Service
    participant DB as Postgres & Redis

    Customer->>GW: POST /api/v1/conversations/{id}/messages
    GW->>GW: Extract Context & Validate JWT / Session Token
    GW->>DB: Check Rate Limit (Sliding Window)
    GW->>Guard: Validate Input (Injection, Jailbreak, PII Redaction)
    
    alt Malicious Input Detected
        Guard-->>GW: Security Violation Alert
        GW-->>Customer: 400 Bad Request / Safe Rejection
    else Input Clean
        Guard->>Agent: Invoke LangGraph Multi-Agent Flow
        Agent->>Agent: Supervisor Classifies Intent
        
        alt Intent = Order Tracking
            Agent->>Shopify: Query Order (Verify customer email/phone match)
            Shopify->>DB: Verify Ownership in Cache/Records
            Shopify-->>Agent: Authorized Order Details (Carrier, Tracking, Status)
        else Intent = Policy / General FAQ
            Agent->>RAG: Hybrid Search (BM25 + Qdrant Dense)
            RAG-->>Agent: Tenant-Scoped Ranked Chunks (RRF + Rerank)
        end

        Agent->>Guard: Validate Synthesized Output (Hallucination & PII check)
        Guard-->>Agent: Output Approved
        Agent->>DB: Persist Messages & Telemetry
        Agent-->>GW: Final Context-Grounded Response
        GW-->>Customer: Return Response + Citations
    end
```
