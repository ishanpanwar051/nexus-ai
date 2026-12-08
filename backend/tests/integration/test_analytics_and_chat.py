import pytest
from httpx import AsyncClient
from app.models.tenant import Tenant


@pytest.mark.asyncio
async def test_end_to_end_customer_chat_and_analytics(
    client: AsyncClient,
    tenant_a: Tenant,
    token_alpha: str,
):
    # 1. Start a conversation anonymously (auto-seeds or resolves tenant)
    conv_res = await client.post("/api/v1/conversations", json={"channel": "web"})
    assert conv_res.status_code == 201
    conv_id = conv_res.json()["data"]["id"]

    # 2. Ask product question -> gets Apex Carbon Fiber Road Bike + api_data
    prod_res = await client.post(
        f"/api/v1/conversations/{conv_id}/messages",
        json={"content": "Can you recommend a lightweight carbon road bike?"},
    )
    assert prod_res.status_code == 200
    prod_data = prod_res.json()["data"]
    assert "Apex Carbon Fiber Road Bike" in prod_data["content"]
    assert prod_data["metadata"]["intent"] == "PRODUCT_INFO"
    assert isinstance(prod_data["metadata"]["api_data"], list)

    # 3. Ask verified order tracking -> gets order api_data
    order_res = await client.post(
        f"/api/v1/conversations/{conv_id}/messages",
        json={"content": "Where is order #1001? Email: alice@example.com"},
    )
    assert order_res.status_code == 200
    order_data = order_res.json()["data"]
    assert "Order #1001" in order_data["content"]
    assert order_data["metadata"]["api_data"]["order_number"] == "1001"

    # 4. Analytics overview returns real counts (no fake 4.85 CSAT when unrated)
    analytics_res = await client.get(
        "/api/v1/analytics/overview",
        headers={"Authorization": f"Bearer {token_alpha}"},
    )
    assert analytics_res.status_code == 200
    metrics = analytics_res.json()["data"]
    assert metrics["total_conversations"] == 1
    assert metrics["average_csat"] is None
    assert metrics["rag_evaluation"]["evaluated"] is True
    assert metrics["rag_recall_at_k"] >= 0.80

    # 5. On-demand RAG evaluation endpoint
    eval_res = await client.post(
        "/api/v1/analytics/evaluate-rag?top_k=3",
        headers={"Authorization": f"Bearer {token_alpha}"},
    )
    assert eval_res.status_code == 200
    assert eval_res.json()["data"]["security_block_rate"] == 1.0

    # 6. Verify AgentExecutionTrace records persisted cleanly with zero cross-tenant leakage
    trace_res = await client.get(
        "/api/v1/analytics/traces",
        headers={"Authorization": f"Bearer {token_alpha}"},
    )
    assert trace_res.status_code == 200
    trace_data = trace_res.json()["data"]
    assert trace_data["summary"]["total_executions"] == 2
    assert trace_data["summary"]["successful_executions"] == 2
    assert len(trace_data["traces"]) == 2
    assert len(trace_data["agent_breakdown"]) >= 3
    first_trace = trace_data["traces"][0]
    assert first_trace["correlation_id"]
    assert len(first_trace["agent_sequence"]) >= 2
    assert len(first_trace["handoffs"]) >= 2


@pytest.mark.asyncio
async def test_storefront_config_and_multiturn_order_verification(
    client: AsyncClient,
    tenant_a: Tenant,
):
    cfg_res = await client.get(
        "/api/v1/conversations/storefront-config",
        headers={"X-Tenant-ID": tenant_a.slug},
    )
    assert cfg_res.status_code == 200
    cfg = cfg_res.json()["data"]
    assert cfg["tenant_name"] == tenant_a.name
    assert cfg["assistant_name"] == "Aria"
    assert "access_token" not in str(cfg)

    conv_res = await client.post(
        "/api/v1/conversations",
        headers={"X-Tenant-ID": tenant_a.slug},
        json={"channel": "widget"},
    )
    assert conv_res.status_code == 201
    conv_id = conv_res.json()["data"]["id"]

    t1 = await client.post(
        f"/api/v1/conversations/{conv_id}/messages",
        headers={"X-Tenant-ID": tenant_a.slug},
        json={"content": "Where is order #1001?"},
    )
    assert t1.status_code == 200
    assert "verify" in t1.json()["data"]["content"].lower()

    t2 = await client.post(
        f"/api/v1/conversations/{conv_id}/messages",
        headers={"X-Tenant-ID": tenant_a.slug},
        json={"content": "alice@example.com"},
    )
    assert t2.status_code == 200
    t2_data = t2.json()["data"]
    assert "1Z9999999999999999" in t2_data["content"]
    assert "Mock" not in t2_data["content"]
