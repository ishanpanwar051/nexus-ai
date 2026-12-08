# Nexus AI — System Design & Engineering Interview Guide

## 1. Key Architectural Decisions & Trade-offs

### Q: Why did you keep single-intent fast paths alongside parallel `Send` fan-out in LangGraph?
Always fanning out across multiple agents adds unnecessary latency and complexity for 80%+ of queries (`"Where is order #1001?"`). In `supervisor.py`, `SupervisorDecision` triggers LangGraph `Send("parallel_branch_node", ...)` **only when multiple independent intents exist** (`requires_parallel=True`) and never parallelizes `HUMAN_ESCALATION` or loop-capped turns (`iteration_count <= 2`). Furthermore, `_turn_scoped_list_reducer` prevents parallel `operator.add` channels from leaking Turn 1 branch outputs into Turn 2 on the same `thread_id` checkpoint.

### Q: How did you make LangGraph checkpointing work seamlessly across SQLite tests and PostgreSQL production?
LangGraph's `MemorySaver` loses state on restarts. `DatabaseCheckpointSaver` inherits from `BaseCheckpointSaver`, uses LangGraph's built-in `JsonPlusSerializer`, and writes byte blobs + `tenant_id` keys to SQLAlchemy tables (`workflow_checkpoints` & `workflow_checkpoint_writes`). In Python `pytest-asyncio`, sharing a single `asyncio.Lock()` across function-scoped event loops throws `RuntimeError: bound to a different event loop`, so `_get_lock()` binds locks per active event loop via `WeakKeyDictionary`. Every query strictly filters by `configurable["tenant_id"]`, ensuring Tenant B or unscoped callers can never read Tenant A's checkpoints even with an identical `thread_id`.

### Q: How do you guarantee AI agents never trigger unauthorized refunds?
By splitting detection (`ReturnRefundAgent` + RAG Policy Validation + Order Ownership Verification) from authorization/execution (`ApprovalService`). The agent only creates an idempotent `PENDING` `ApprovalRequest` keyed by `(tenant_id, idempotency_key)` and replies transparently that no funds moved. Execution happens ONLY behind `POST /api/v1/approvals/{id}/approve`, where both FastAPI `RoleChecker` and `ApprovalService._assert_reviewer_authorized()` verify `store_owner`/`platform_admin` role, `tenant_id` ownership, and `status == "PENDING"` (returning `409 Conflict` on double-clicks).

### Q: Why forbid silent mock fallbacks when a real Shopify store is connected?
Silent mock fallbacks in SaaS commerce create dangerous hallucinations: if the live store experiences a transient 502, returning mock "Order #1001" or fake Velocita Bikes pricing misleads shoppers with another store's catalog. `ShopifyClient._should_use_mock()` restricts mock responses solely to `USE_MOCK_SHOPIFY=True`, disconnected dev environments, or explicit merchant `demo_mode=True` opt-in. Connected stores retry `429`/`5xx` with exponential backoff and raise structured `502 SHOPIFY_UPSTREAM_ERROR` handled gracefully by `FailureRecoveryExecutor`.

### Q: What explains why Hybrid+Rerank outperforms Dense-Only in offline benchmarks?
In offline deterministic tests (`USE_MOCK_LLM=True`), dense vectors use deterministic SHA-256 character hashing (`embedding_service`), which lacks true semantic synonym clustering, giving `dense_only` MRR `0.5000`. Fusing with `BM25Retriever` via RRF (`k=60`) raises MRR to `0.7778`, and `HybridLexicalReranker` restores top precision cleanly to **MRR `0.9444`** and **NDCG@3 `0.9590`** in `2.48 ms` — verified by actual measured evaluation runs, never synthetic numbers.
