# Nexus AI — 12-Phase Production Upgrade Plan

This blueprint covers upgrading the existing Nexus AI codebase to enterprise multi-tenant production readiness while preserving all existing APIs, UI, SQLite/PostgreSQL compatibility, and passing tests.

---

## Phase 1: Repository Inspection & Documentation Baseline
- Audit backend, LangGraph agents, Hybrid RAG, Shopify client/OAuth, security, models, Alembic, frontend, Docker, and CI.
- Deliver `ARCHITECTURE_AUDIT.md`, `EXISTING_FEATURES.md`, `IMPLEMENTATION_PLAN.md`, and `IMPLEMENTATION_PROGRESS.md`.

## Phase 2: Advanced Multi-Agent Orchestration
- Add Pydantic structured routing (`SupervisorDecision`: `primary_intent`, `secondary_intents`, `is_multi_intent`, `confidence`, `routing_reason`, `target_agents`).
- Add structured `AgentHandoff` tracking (`source_agent`, `target_agent`, `reason`, `state_snapshot`, `timestamp`).
- Implement true parallel branch execution in LangGraph (`fan_out_parallel` + `synthesize_parallel_node`) for independent multi-intent queries (e.g., order status + product question) while keeping dependent checks sequential.
- Add unit & integration tests verifying single-intent, multi-intent parallel synthesis, and handoff trails.

## Phase 3: Persistent Workflow State & Failure Recovery
- Implement durable DB checkpointer (`WorkflowCheckpoint` model + `DatabaseCheckpointSaver` implementing LangGraph's async checkpointer contract) scoped strictly by `tenant_id` and compatible with SQLite & PostgreSQL, replacing ephemeral `MemorySaver`.
- Implement safe checkpoint cleanup helper.
- Add per-node/tool retry policies with exponential backoff, `asyncio.wait_for` timeouts, max retry limits, and graceful fallback responses.
- Add interruption/resumption and failure recovery tests.

## Phase 4: Real Shopify Integration Hardening
- Upgrade `ShopifyClient` to support Shopify `Link` pagination, `429 Retry-After` and `X-Shopify-Shop-Api-Call-Limit` throttling awareness, exponential backoff retries, request timeouts, explicit SKU lookup, and inventory retrieval.
- Enforce live-vs-demo boundary: never fall back to `mock_shopify` when a real store is connected unless the merchant explicitly enables `demo_mode` in tenant settings; return structured verification/service errors instead of invented data.
- Add durable webhook replay/duplicate delivery protection (`webhook_id` / delivery tracking + timestamp tolerance).
- Add tests covering pagination, `429` retry, SKU lookup, live-store non-fallback, and duplicate webhooks.

## Phase 5: Human-in-the-Loop (HITL) Approval System
- Add `ApprovalRequest` model (`id`, `tenant_id`, `conversation_id`, `ticket_id`, `action_type`, `status`, `order_number`, `customer_email`, `amount`, `currency`, `payload_json`, `policy_check_json`, `requested_by_agent`, `reviewed_by_user_id`, `rejection_reason`, `idempotency_key`, timestamps).
- Add policy validation + approval request creation in LangGraph workflow whenever sensitive actions (`REFUND`, `CANCEL_ORDER`, `REPLACEMENT`, merchant-configured operations) are requested.
- Build `/api/v1/approvals` endpoints (`GET /`, `GET /{id}`, `POST /{id}/approve`, `POST /{id}/reject`) with strict RBAC (`store_owner`, `platform_admin`), independent backend tenant verification, idempotent execution guard, and `AuditLog` entries.
- Add HITL unit, API, and cross-tenant security tests.

## Phase 6: Independent Agent & RAG Evaluation System
- Upgrade `LLMClient` to return/record token usage & provider/model metadata where available.
- Create `EvaluationRun` DB model + benchmark datasets and expand `services/evaluation/evaluator.py` for:
  - **4-Mode RAG Comparison:** Dense only, BM25 only, Hybrid (RRF), Hybrid + Reranking measuring Recall@K, Precision@K, MRR, NDCG@K, Faithfulness, Answer Relevancy, Citation Accuracy, and latency.
  - **Per-Agent Evaluations:** Supervisor, Order, Product, Policy, Security, plus Overall metrics (completion rate, escalation rate, latency, tokens, estimated cost).
- Expose `GET /api/v1/analytics/evaluations`, `POST /api/v1/analytics/evaluate-rag`, and `POST /api/v1/analytics/evaluate-agents`.
- Add evaluation benchmark unit/integration tests verifying all reported metrics come strictly from executed test runs.

## Phase 7: Security & Tenant Isolation Hardening
- Fix `GET /api/v1/security/events` so `tenant_id == None` events are visible only to `platform_admin`.
- Require authentication + rate limiting on `POST /api/v1/security/scan`; apply rate limiting on customer conversation/message endpoints.
- Harden `ContextCompressor` to escape XML delimiters (`<document>`, `</retrieved_context>`) and strip/neutralize embedded prompt-injection directives inside retrieved documents.
- Expand `InjectionDetector` (XML breakout, encoding obfuscation, malicious URLs) and `PiiScrubber` (email/phone redaction helpers for audit/security logging without breaking order verification).
- Enforce tenant ownership checks across checkpoints, approvals, conversations, documents, tickets, and Shopify connections, plus comprehensive cross-tenant security tests.

## Phase 8: Complete Execution Tracing & Observability
- Add `AgentExecutionTrace` DB model recording `conversation_id`, `tenant_id`, `correlation_id`, `agent_sequence_json`, per-agent start/end/duration ms, tool calls/failures, LLM provider/model, prompt/completion tokens, estimated cost, retries, confidence, and escalation reason.
- Link OpenTelemetry spans & structlog without logging secrets or raw PII.
- Expose `/api/v1/analytics/traces` (list, filter, summary stats) powering `/admin/agent-monitoring`.

## Phase 9: Admin Dashboard & Frontend Real-Data Polish
- Add `/admin/agent-monitoring` (executions, success/failure rates, latency, per-agent stats, tokens, cost, recent errors, trace table).
- Add `/admin/approvals` (Pending/Approved/Rejected queue with one-click Approve, Reject reason modal, and audit details).
- Upgrade `/admin/rag-analytics` with 4-mode RAG comparison chart/table, per-agent evaluation metrics, and persisted historical comparisons.
- Replace/remove misleading hardcoded mock arrays in `tickets`, `security` (fixing hydration warning), `orders`, and `agent-config`, connecting controls directly to live APIs with clean empty states; update `admin/layout.tsx` nav.

## Phase 10: Database Indexing, Alembic Migrations & Test Expansion
- Add composite tenant-scoped indexes (`tenant_id, created_at`, etc.) across SQLAlchemy models.
- Generate clean Alembic migrations in `backend/alembic/versions/` and verify `alembic upgrade head` on clean SQLite while ensuring PostgreSQL compatibility.
- Add comprehensive backend tests (unit, integration, security, evaluation) and frontend tests + lint check.

## Phase 11: Docker & CI/CD Hardening
- Review/harden `backend/Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml` (healthchecks, migrations/readiness, non-root execution, env safety).
- Update `.github/workflows/ci.yml` to run backend flake8/pytest, Alembic migration check, frontend lint/tests/production build, and Docker compose validation.

## Phase 12: Complete Documentation Suite & Final Verification
- Deliver updated `README.md` and `docs/`: `ARCHITECTURE.md`, `AGENT_WORKFLOW.md`, `RAG_PIPELINE.md`, `SHOPIFY_INTEGRATION.md`, `SECURITY.md`, `EVALUATION.md`, `DEPLOYMENT.md`, `API_REFERENCE.md`, `INTERVIEW_GUIDE.md` (with Mermaid diagrams) and final `IMPLEMENTATION_PROGRESS.md`.
- Re-run all backend tests, Alembic check, flake8, frontend lint/tests/build, and live server verification after final edits.
