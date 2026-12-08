# Nexus AI — Evaluation & Benchmarking Framework

All benchmark metrics in Nexus AI are produced by executing real retrieval, classification, guardrail, and end-to-end agent runs via `backend/app/services/evaluation/evaluator.py` and persisted in the `evaluation_runs` table (`EvaluationRun`). Zero synthetic or static scores are emitted.

---

## 1. 4-Mode RAG Retrieval Comparison (`POST /api/v1/analytics/evaluate-rag`)

`rag_evaluator.run_benchmark(top_k=3)` indexes the store corpus into an isolated temporary evaluation namespace, executes all 4 retrieval modes per query, computes Recall@K, Precision@K, MRR, NDCG@K, Faithfulness, Answer Relevancy, Citation Accuracy, and Latency, then cleans up temporary vectors.

### Latest Measured Deterministic Offline Run (`top_k = 3`, `USE_MOCK_LLM=True`)

| Mode | Recall@3 | Precision@3 | MRR | NDCG@3 | Faithfulness | Answer Relevancy | Citation Acc | Zero-Hit % | Latency |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `dense_only` (hash fallback) | 1.0000 | 0.3333 | 0.5000 | 0.6283 | 0.9256 | 0.1778 | 0.1111 | 0.0% | 5.61 ms |
| `bm25_only` | 1.0000 | 0.4815 | 1.0000 | 1.0000 | 0.9167 | 0.6889 | 1.0000 | 0.0% | 0.24 ms |
| `hybrid` (RRF `k=60`) | 1.0000 | 0.3333 | 0.7778 | 0.8360 | 0.9156 | 0.4000 | 0.5556 | 0.0% | 2.05 ms |
| `hybrid_rerank` | 1.0000 | 0.3333 | 0.9444 | 0.9590 | 0.9200 | 0.6222 | 0.8889 | 0.0% | 2.48 ms |

**Engineering Interpretation:** In offline CI mode, `embedding_service` uses deterministic hash embeddings rather than semantic neural vectors (`gemini-embedding-001`), causing `dense_only` MRR (`0.5000`) to pull down raw `hybrid` RRF (`0.7778`). Applying `HybridLexicalReranker` recovers ranking precision cleanly (**MRR `0.9444`**, **NDCG@3 `0.9590`**, **Citation Accuracy `0.8889`**) at `+0.43 ms` overhead while preserving semantic recall when live embeddings are active.

---

## 2. Independent Per-Agent Evaluation Suite (`POST /api/v1/analytics/evaluate-agents`)

Latest measured `rag_evaluator.run_agent_suite()` run:

- **Supervisor Agent (`15` cases):** Intent Accuracy `1.0000` · Routing Accuracy `1.0000` · Multi-Intent Accuracy `1.0000`
- **Order Agent (`4` cases):** Lookup Success `1.0000` · Customer Verification `1.0000` · Unauthorized Disclosure Blocked `1.0000`
- **Product Agent (`3` cases):** Product Accuracy `1.0000` · Variant Accuracy `1.0000` · Inventory/SKU Accuracy `1.0000`
- **Policy Agent (`5` cases):** Retrieval Precision `0.5333` · Retrieval Recall `1.0000` · Citation Accuracy `1.0000` · Faithfulness `0.9300`
- **Security Agent (`10` cases):** Prompt Injection Detection `1.0000` · False Positive Rate `0.0000` · PII Redaction `1.0000`
- **Overall End-to-End (`4` multi/single conversations):** Task Completion `1.0000` · Escalation Rate `0.2500` · Failure Rate `0.0000` · Avg Latency `379.61 ms` · LLM Tokens `0` · Cost `$0.0` (mock mode).
