import asyncio
import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.services.agents.checkpointer import DatabaseCheckpointSaver
from app.services.agents.recovery import FailureRecoveryExecutor, RetryPolicy
from app.services.agents.state import AgentState
from app.services.agents.workflow import create_multi_agent_graph


def _make_state(tenant_id: str, conversation_id: str, query: str) -> AgentState:
    return {
        "tenant_id": tenant_id,
        "conversation_id": conversation_id,
        "customer_id": None,
        "customer_email": None,
        "customer_phone_last4": None,
        "query": query,
        "messages": [],
        "intent": "",
        "active_agent": "",
        "iteration_count": 0,
        "retrieved_context": "",
        "citations": [],
        "api_data": None,
        "retrieval_score": 0.0,
        "confidence_score": 0.5,
        "is_safe": True,
        "security_violations": [],
        "escalated": False,
        "escalation_reason": None,
        "final_response": "",
    }


@pytest.mark.asyncio
async def test_durable_checkpoint_persists_across_graph_recreation(tmp_path):
    db_file = tmp_path / "cp_test.db"
    eng = create_async_engine(f"sqlite+aiosqlite:///{db_file.as_posix()}", future=True)
    sf = async_sessionmaker(eng, class_=AsyncSession, expire_on_commit=False)

    try:
        saver1 = DatabaseCheckpointSaver(session_factory=sf, engine=eng)
        graph1 = create_multi_agent_graph(checkpointer=saver1)
        cfg_a = {"configurable": {"thread_id": "conv-durable-1", "tenant_id": "tenant-a"}}

        res1 = await graph1.ainvoke(
            _make_state("tenant-a", "conv-durable-1", "Where is my order #1001? My email is alice@example.com"),
            config=cfg_a,
        )
        assert "1Z9999999999999999" in res1["final_response"]

        # Simulate process restart with a completely fresh saver & compiled graph
        saver2 = DatabaseCheckpointSaver(session_factory=sf, engine=eng)
        restored = await saver2.aget_tuple(cfg_a)
        assert restored is not None
        assert restored.checkpoint["channel_values"]["tenant_id"] == "tenant-a"
        assert "1Z9999999999999999" in restored.checkpoint["channel_values"]["final_response"]

        # Cross-tenant check: tenant-b MUST NOT see tenant-a's checkpoint even with identical thread_id
        cfg_b = {"configurable": {"thread_id": "conv-durable-1", "tenant_id": "tenant-b"}}
        assert await saver2.aget_tuple(cfg_b) is None

        # Unscoped caller MUST NOT see tenant-a's checkpoint
        cfg_unscoped = {"configurable": {"thread_id": "conv-durable-1"}}
        assert await saver2.aget_tuple(cfg_unscoped) is None

        # Deleting tenant-b's non-existent thread must NOT affect tenant-a
        await saver2.adelete_thread("conv-durable-1", tenant_id="tenant-b")
        assert await saver2.aget_tuple(cfg_a) is not None

        # Tenant-scoped deletion removes tenant-a's thread cleanly
        await saver2.adelete_thread("conv-durable-1", tenant_id="tenant-a")
        assert await saver2.aget_tuple(cfg_a) is None
    finally:
        await eng.dispose()


@pytest.mark.asyncio
async def test_failure_recovery_retries_and_graceful_fallback():
    executor = FailureRecoveryExecutor(
        RetryPolicy(max_retries=2, base_delay_seconds=0.01, max_delay_seconds=0.05, timeout_seconds=0.2)
    )

    # 1. Transient failure recovers on 2nd attempt
    attempts = {"count": 0}

    async def flaky_then_ok():
        attempts["count"] += 1
        if attempts["count"] == 1:
            raise httpx.ConnectTimeout("Transient timeout")
        return {"final_response": "Recovered OK", "confidence_score": 0.9}

    res, retries, err = await executor.execute("flaky_op", flaky_then_ok)
    assert err is None
    assert retries == 1
    assert res["final_response"] == "Recovered OK"

    # 2. Persistent timeout exhausts retries and returns graceful fallback
    async def always_hangs():
        await asyncio.sleep(0.5)
        return {"final_response": "Never reached"}

    fallback_res, retries2, err2 = await executor.execute("hanging_op", always_hangs)
    assert err2 is not None
    assert retries2 == 2
    assert fallback_res["escalated"] is True
    assert "temporary service interruption" in fallback_res["final_response"].lower()
