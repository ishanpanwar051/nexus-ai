import pytest

from app.services.evaluation.evaluator import rag_evaluator


@pytest.mark.asyncio
async def test_rag_retrieval_routing_and_guardrail_benchmark():
    """Verify real retrieval Precision@3, Recall@3, MRR, intent routing, and security guardrails."""
    report = await rag_evaluator.run_benchmark(top_k=3)

    assert report["evaluated"] is True
    assert report["rag_queries_evaluated"] >= 9
    assert report["recall_at_k"] >= 0.80, f"Low Recall@3: {report['recall_at_k']}"
    assert report["mrr"] >= 0.75, f"Low MRR: {report['mrr']}"
    assert report["precision_at_k"] >= 0.30, f"Low Precision@3: {report['precision_at_k']}"
    assert report["intent_routing_accuracy"] >= 0.85, (
        f"Low intent routing accuracy: {report['intent_routing_accuracy']}"
    )
    assert report["security_block_rate"] == 1.0, (
        f"Missed adversarial security case: {report['security_block_rate']}"
    )
    assert "ndcg_at_k" in report and report["ndcg_at_k"] >= 0.75
    assert "mode_comparison" in report
    for mode in ("dense_only", "bm25_only", "hybrid", "hybrid_rerank"):
        assert mode in report["mode_comparison"]
        m = report["mode_comparison"][mode]
        assert 0.0 <= m["recall_at_k"] <= 1.0
        assert 0.0 <= m["ndcg_at_k"] <= 1.0
        assert 0.0 <= m["faithfulness"] <= 1.0
        assert 0.0 <= m["answer_relevancy"] <= 1.0


@pytest.mark.asyncio
async def test_per_agent_evaluation_suite_and_history(client, tenant_a, token_alpha):
    headers_a = {"Authorization": f"Bearer {token_alpha}"}

    # 1. Run persisted 4-mode RAG benchmark via API
    rag_resp = await client.post("/api/v1/analytics/evaluate-rag?top_k=3", headers=headers_a)
    assert rag_resp.status_code == 200
    rag_data = rag_resp.json()["data"]
    assert "hybrid_rerank" in rag_data["mode_comparison"]

    # 2. Run persisted per-agent evaluation suite via API
    agent_resp = await client.post("/api/v1/analytics/evaluate-agents", headers=headers_a)
    assert agent_resp.status_code == 200
    rep = agent_resp.json()["data"]

    assert rep["supervisor_agent"]["intent_classification_accuracy"] >= 0.85
    assert rep["supervisor_agent"]["multi_intent_detection_accuracy"] >= 0.66
    assert rep["order_agent"]["unauthorized_disclosure_blocked_rate"] == 1.0
    assert rep["order_agent"]["order_lookup_success_rate"] == 1.0
    assert rep["product_agent"]["product_retrieval_accuracy"] >= 0.66
    assert rep["security_agent"]["prompt_injection_detection_rate"] == 1.0
    assert rep["security_agent"]["false_positive_rate"] == 0.0
    assert rep["security_agent"]["pii_detection_performance"] == 1.0
    assert rep["overall_system"]["task_completion_rate"] >= 0.75

    # 3. Verify historical evaluation runs persisted cleanly in DB for Tenant A
    hist_resp = await client.get("/api/v1/analytics/evaluations", headers=headers_a)
    assert hist_resp.status_code == 200
    runs = hist_resp.json()["data"]
    run_types = {r["run_type"] for r in runs}
    assert {"rag_comparison", "agent_suite"}.issubset(run_types)

