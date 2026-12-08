import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Union
from langgraph.graph import END, StateGraph
from langgraph.types import Send

from app.services.agents.checkpointer import workflow_checkpointer
from app.services.agents.recovery import failure_recovery
from app.services.agents.security_agent import security_agent
from app.services.agents.specialized import (
    GeneralInquiryAgent,
    HumanEscalationAgent,
    OrderSupportAgent,
    PolicyRetrievalAgent,
    ProductInformationAgent,
    ReturnRefundAgent,
)
from app.services.agents.state import AgentHandoff, AgentState
from app.services.agents.supervisor import supervisor_agent
from app.services.llm.llm_client import llm_client


AGENT_DISPLAY_TITLES: Dict[str, str] = {
    "order_agent": "Order Support",
    "product_agent": "Product Information",
    "shipping_agent": "Shipping Policy",
    "return_agent": "Returns & Refunds",
    "general_agent": "General Inquiry",
    "retrieval_agent": "Store Knowledge Base",
}


async def _execute_domain_agent(agent_name: str, state: AgentState) -> Dict[str, Any]:
    """Execute one domain specialist agent for either sequential or parallel orchestration."""
    if agent_name == "order_agent":
        return await OrderSupportAgent.process(state)
    if agent_name == "product_agent":
        return await ProductInformationAgent.process(state)
    if agent_name == "shipping_agent":
        return await PolicyRetrievalAgent.process(state, domain_hint="Shipping Delivery Transit")
    if agent_name == "return_agent":
        return await ReturnRefundAgent.process(state)
    if agent_name == "general_agent":
        return await GeneralInquiryAgent.process(state)
    if agent_name == "escalation_agent":
        return await HumanEscalationAgent.process(state)
    return await PolicyRetrievalAgent.process(state, domain_hint="")


async def _run_recovered_agent(agent_name: str, state: AgentState) -> Dict[str, Any]:
    """Run an agent step under failure recovery (timeouts, retries, fallback) and trace timing."""
    start_iso = datetime.now(timezone.utc).isoformat()
    t0 = time.perf_counter()

    result, retries_used, err_msg = await failure_recovery.execute(
        operation_name=agent_name,
        fn=lambda: _execute_domain_agent(agent_name, state),
    )

    end_iso = datetime.now(timezone.utc).isoformat()
    duration_ms = int((time.perf_counter() - t0) * 1000)

    trace_entry = {
        "agent_name": agent_name,
        "started_at": start_iso,
        "ended_at": end_iso,
        "duration_ms": duration_ms,
        "retries": retries_used,
        "status": "fallback" if err_msg else "success",
        "error": err_msg,
        "tool_calls": [agent_name] if agent_name in ("order_agent", "product_agent") else [],
        "tool_failures": 1 if err_msg else 0,
    }
    res = dict(result)
    res["retry_count"] = state.get("retry_count", 0) + retries_used
    res["agent_traces"] = [trace_entry]
    return res


def _handoff_record(
    source: str,
    target: str,
    reason: str,
    state: AgentState,
) -> Dict[str, Any]:
    return AgentHandoff(
        source_agent=source,
        target_agent=target,
        reason=reason,
        state_snapshot={
            "intent": state.get("intent", ""),
            "confidence_score": state.get("confidence_score", 0.5),
            "iteration_count": state.get("iteration_count", 0),
        },
    ).model_dump()


# --- NODE DEFINITIONS ---

async def input_security_node(state: AgentState) -> Dict[str, Any]:
    llm_client.reset_usage_tracker()
    t0 = time.perf_counter()
    start_iso = datetime.now(timezone.utc).isoformat()
    query = state.get("query", "")
    is_safe, violations = security_agent.scan_input(query)
    duration_ms = int((time.perf_counter() - t0) * 1000)
    trace = {
        "agent_name": "security_input_agent",
        "started_at": start_iso,
        "ended_at": datetime.now(timezone.utc).isoformat(),
        "duration_ms": duration_ms,
        "retries": 0,
        "status": "blocked" if not is_safe else "success",
        "error": None,
        "tool_calls": ["injection_detector.scan"],
        "tool_failures": 0,
    }

    if not is_safe:
        handoff = _handoff_record(
            "input_security_node",
            "output_security_node",
            "Blocked unsafe input due to prompt injection or policy violation.",
            state,
        )
        return {
            "is_safe": False,
            "security_violations": violations,
            "final_response": "Security Notice: Your query could not be processed due to a security violation.",
            "confidence_score": 0.0,
            "escalated": False,
            "retry_count": 0,
            "parallel_results": [{"__reset__": True}],
            "handoffs": [{"__reset__": True}, handoff],
            "agent_traces": [{"__reset__": True}, trace],
        }

    redacted_query = security_agent.redact_pii(query)
    handoff = _handoff_record(
        "input_security_node",
        "supervisor_node",
        "Input security screening passed.",
        state,
    )
    return {
        "is_safe": True,
        "security_violations": [],
        "query": redacted_query,
        "retry_count": 0,
        "parallel_results": [{"__reset__": True}],
        "handoffs": [{"__reset__": True}, handoff],
        "agent_traces": [{"__reset__": True}, trace],
    }


async def supervisor_node(state: AgentState) -> Dict[str, Any]:
    t0 = time.perf_counter()
    start_iso = datetime.now(timezone.utc).isoformat()
    res = await supervisor_agent.route(state)
    trace = {
        "agent_name": "supervisor_node",
        "started_at": start_iso,
        "ended_at": datetime.now(timezone.utc).isoformat(),
        "duration_ms": int((time.perf_counter() - t0) * 1000),
        "retries": 0,
        "status": "success",
        "error": None,
        "tool_calls": ["intent_classifier"],
        "tool_failures": 0,
    }
    res["agent_traces"] = [trace]
    return res


async def order_agent_node(state: AgentState) -> Dict[str, Any]:
    res = await _run_recovered_agent("order_agent", state)
    res["handoffs"] = [
        _handoff_record("order_agent", "evaluation_node", "Order lookup completed.", state)
    ]
    return res


async def product_agent_node(state: AgentState) -> Dict[str, Any]:
    res = await _run_recovered_agent("product_agent", state)
    res["handoffs"] = [
        _handoff_record("product_agent", "evaluation_node", "Product catalog lookup completed.", state)
    ]
    return res


async def shipping_agent_node(state: AgentState) -> Dict[str, Any]:
    res = await _run_recovered_agent("shipping_agent", state)
    res["handoffs"] = [
        _handoff_record("shipping_agent", "evaluation_node", "Shipping policy lookup completed.", state)
    ]
    return res


async def return_agent_node(state: AgentState) -> Dict[str, Any]:
    res = await _run_recovered_agent("return_agent", state)
    res["handoffs"] = [
        _handoff_record("return_agent", "evaluation_node", "Return policy lookup completed.", state)
    ]
    return res


async def retrieval_agent_node(state: AgentState) -> Dict[str, Any]:
    res = await _run_recovered_agent("retrieval_agent", state)
    res["handoffs"] = [
        _handoff_record("retrieval_agent", "evaluation_node", "Knowledge base retrieval completed.", state)
    ]
    return res


async def general_agent_node(state: AgentState) -> Dict[str, Any]:
    res = await _run_recovered_agent("general_agent", state)
    res["handoffs"] = [
        _handoff_record("general_agent", "evaluation_node", "General inquiry handled.", state)
    ]
    return res


async def parallel_branch_node(state: AgentState) -> Dict[str, Any]:
    """Execute one specialized branch in a LangGraph Send parallel superstep with recovery."""
    agent_name = state.get("branch_agent", "retrieval_agent")
    result = await _run_recovered_agent(agent_name, state)
    branch_output = {
        "agent": agent_name,
        "title": AGENT_DISPLAY_TITLES.get(agent_name, agent_name),
        "response": result.get("final_response", ""),
        "confidence_score": result.get("confidence_score", 0.5),
        "retrieved_context": result.get("retrieved_context", ""),
        "citations": result.get("citations", []),
        "api_data": result.get("api_data"),
        "escalated": result.get("escalated", False),
        "escalation_reason": result.get("escalation_reason"),
        "retries": result.get("retry_count", 0),
        "approval_required": result.get("approval_required", False),
        "approval_action_type": result.get("approval_action_type"),
    }
    handoff = _handoff_record(
        agent_name,
        "synthesize_parallel_node",
        f"Parallel branch execution completed for {agent_name}.",
        state,
    )
    return {
        "parallel_results": [branch_output],
        "handoffs": [handoff],
        "agent_traces": result.get("agent_traces", []),
    }


async def synthesize_parallel_node(state: AgentState) -> Dict[str, Any]:
    """Combine independent parallel agent outputs into a unified response before evaluation."""
    raw_results = state.get("parallel_results", [])
    target_order = {name: idx for idx, name in enumerate(state.get("target_agents", []))}
    ordered_results = sorted(
        raw_results,
        key=lambda r: target_order.get(r.get("agent", ""), 999),
    )

    if not ordered_results:
        return {
            "final_response": "I couldn't gather enough information to answer your multi-part request.",
            "confidence_score": 0.35,
            "handoffs": [
                _handoff_record(
                    "synthesize_parallel_node",
                    "evaluation_node",
                    "No parallel branch outputs found.",
                    state,
                )
            ],
        }

    sections: List[str] = []
    combined_contexts: List[str] = []
    merged_citations: List[Dict[str, Any]] = []
    seen_citations = set()
    confidences: List[float] = []
    api_branches: Dict[str, Any] = {}
    any_escalated = False
    escalation_reason = None
    total_branch_retries = 0
    any_approval = False
    approval_action = None

    for item in ordered_results:
        agent_name = item.get("agent", "agent")
        title = item.get("title", agent_name)
        resp_text = (item.get("response") or "").strip()
        if resp_text:
            sections.append(f"### {title}\n{resp_text}")
        ctx = (item.get("retrieved_context") or "").strip()
        if ctx:
            combined_contexts.append(f"[{title}]\n{ctx}")
        for cit in item.get("citations") or []:
            key = (cit.get("document_title"), cit.get("chunk_index"))
            if key not in seen_citations:
                seen_citations.add(key)
                merged_citations.append(cit)
        confidences.append(float(item.get("confidence_score", 0.5)))
        total_branch_retries += int(item.get("retries", 0))
        if item.get("api_data") is not None:
            api_branches[agent_name] = item["api_data"]
        if item.get("escalated"):
            any_escalated = True
            escalation_reason = item.get("escalation_reason") or escalation_reason
        if item.get("approval_required"):
            any_approval = True
            approval_action = item.get("approval_action_type") or approval_action

    deterministic_combined = "\n\n".join(sections)
    llm_merged = await llm_client.synthesize_parallel_answer(
        query=state.get("query", ""),
        branch_outputs=ordered_results,
        chat_history=state.get("messages"),
        store_name=state.get("store_name") or "Our Store",
        assistant_name=state.get("assistant_name") or "Aria",
    )
    final_text = llm_merged or deterministic_combined
    avg_conf = round(sum(confidences) / len(confidences), 2) if confidences else 0.5
    executed_names = [r.get("agent", "") for r in ordered_results if r.get("agent")]

    handoff = _handoff_record(
        "synthesize_parallel_node",
        "evaluation_node",
        f"Merged outputs from {', '.join(executed_names)}.",
        state,
    )

    return {
        "final_response": final_text,
        "retrieved_context": "\n\n".join(combined_contexts),
        "citations": merged_citations,
        "confidence_score": avg_conf,
        "api_data": {"branches": api_branches} if api_branches else None,
        "escalated": any_escalated,
        "escalation_reason": escalation_reason,
        "approval_required": any_approval,
        "approval_action_type": approval_action,
        "active_agent": "+".join(executed_names) if executed_names else "parallel_orchestrator",
        "retry_count": state.get("retry_count", 0) + total_branch_retries,
        "handoffs": [handoff],
    }


async def evaluation_node(state: AgentState) -> Dict[str, Any]:
    t0 = time.perf_counter()
    start_iso = datetime.now(timezone.utc).isoformat()

    if state.get("iteration_count", 0) >= 4:
        return {
            "escalated": True,
            "escalation_reason": "Max reasoning loop limit reached. Escalating to human agent.",
            "handoffs": [
                _handoff_record(
                    "evaluation_node",
                    "escalation_node",
                    "Iteration loop threshold reached.",
                    state,
                )
            ],
        }

    confidence = state.get("confidence_score", 0.5)
    retrieved = state.get("retrieved_context", "")
    resp = state.get("final_response", "")

    _, eval_conf, safe_resp = await security_agent.avalidate_output(resp, retrieved)
    combined_confidence = round((confidence + eval_conf) / 2.0, 2)

    trace = {
        "agent_name": "evaluation_node",
        "started_at": start_iso,
        "ended_at": datetime.now(timezone.utc).isoformat(),
        "duration_ms": int((time.perf_counter() - t0) * 1000),
        "retries": 0,
        "status": "escalated" if (combined_confidence < 0.40 or state.get("escalated")) else "success",
        "error": None,
        "tool_calls": ["security_agent.avalidate_output"],
        "tool_failures": 0,
    }

    if combined_confidence < 0.40 and not state.get("escalated"):
        return {
            "final_response": safe_resp,
            "confidence_score": combined_confidence,
            "escalated": True,
            "escalation_reason": "Low retrieval confidence. Stopping autonomous guessing.",
            "handoffs": [
                _handoff_record(
                    "evaluation_node",
                    "escalation_node",
                    "Low confidence fallback to human specialist.",
                    state,
                )
            ],
            "agent_traces": [trace],
        }

    return {
        "final_response": safe_resp,
        "confidence_score": combined_confidence,
        "handoffs": [
            _handoff_record(
                "evaluation_node",
                "output_security_node",
                f"Evaluation passed with confidence {combined_confidence}.",
                state,
            )
        ],
        "agent_traces": [trace],
    }


async def escalation_node(state: AgentState) -> Dict[str, Any]:
    res = await HumanEscalationAgent.process(state)
    res["handoffs"] = [
        _handoff_record("escalation_node", "output_security_node", "Escalation notice prepared.", state)
    ]
    return res


async def output_security_node(state: AgentState) -> Dict[str, Any]:
    resp = state.get("final_response", "")
    usage = llm_client.get_usage_snapshot()
    return {
        "final_response": security_agent.redact_pii(resp),
        "prompt_tokens": usage.get("prompt_tokens", 0),
        "completion_tokens": usage.get("completion_tokens", 0),
        "total_tokens": usage.get("total_tokens", 0),
        "estimated_cost_usd": usage.get("estimated_cost_usd", 0.0),
    }


# --- CONDITIONAL ROUTING FUNCTIONS ---

def route_after_input_security(state: AgentState) -> str:
    if not state.get("is_safe", True):
        return "output_security_node"
    return "supervisor_node"


def route_from_supervisor(state: AgentState) -> Union[str, List[Send]]:
    if state.get("requires_parallel") and len(state.get("target_agents", [])) >= 2:
        targets = [
            t for t in state.get("target_agents", []) if t != "escalation_agent"
        ]
        if len(targets) >= 2:
            return [
                Send("parallel_branch_node", {**state, "branch_agent": target})
                for target in targets
            ]

    agent = state.get("active_agent", "retrieval_agent")
    mapping = {
        "order_agent": "order_agent_node",
        "product_agent": "product_agent_node",
        "shipping_agent": "shipping_agent_node",
        "return_agent": "return_agent_node",
        "general_agent": "general_agent_node",
        "retrieval_agent": "retrieval_agent_node",
        "escalation_agent": "escalation_node",
    }
    return mapping.get(agent, "retrieval_agent_node")


def route_after_evaluation(state: AgentState) -> str:
    if state.get("escalated"):
        return "escalation_node"
    return "output_security_node"


# --- BUILD STATE GRAPH ---

def create_multi_agent_graph(checkpointer=None):
    workflow = StateGraph(AgentState)

    workflow.add_node("input_security_node", input_security_node)
    workflow.add_node("supervisor_node", supervisor_node)
    workflow.add_node("order_agent_node", order_agent_node)
    workflow.add_node("product_agent_node", product_agent_node)
    workflow.add_node("shipping_agent_node", shipping_agent_node)
    workflow.add_node("return_agent_node", return_agent_node)
    workflow.add_node("general_agent_node", general_agent_node)
    workflow.add_node("retrieval_agent_node", retrieval_agent_node)
    workflow.add_node("parallel_branch_node", parallel_branch_node)
    workflow.add_node("synthesize_parallel_node", synthesize_parallel_node)
    workflow.add_node("evaluation_node", evaluation_node)
    workflow.add_node("escalation_node", escalation_node)
    workflow.add_node("output_security_node", output_security_node)

    workflow.set_entry_point("input_security_node")

    workflow.add_conditional_edges(
        "input_security_node",
        route_after_input_security,
        {"output_security_node": "output_security_node", "supervisor_node": "supervisor_node"},
    )

    workflow.add_conditional_edges(
        "supervisor_node",
        route_from_supervisor,
        [
            "order_agent_node",
            "product_agent_node",
            "shipping_agent_node",
            "return_agent_node",
            "general_agent_node",
            "retrieval_agent_node",
            "escalation_node",
            "parallel_branch_node",
        ],
    )

    workflow.add_edge("order_agent_node", "evaluation_node")
    workflow.add_edge("product_agent_node", "evaluation_node")
    workflow.add_edge("shipping_agent_node", "evaluation_node")
    workflow.add_edge("return_agent_node", "evaluation_node")
    workflow.add_edge("general_agent_node", "evaluation_node")
    workflow.add_edge("retrieval_agent_node", "evaluation_node")

    workflow.add_edge("parallel_branch_node", "synthesize_parallel_node")
    workflow.add_edge("synthesize_parallel_node", "evaluation_node")

    workflow.add_conditional_edges(
        "evaluation_node",
        route_after_evaluation,
        {
            "escalation_node": "escalation_node",
            "output_security_node": "output_security_node",
        },
    )

    workflow.add_edge("escalation_node", "output_security_node")
    workflow.add_edge("output_security_node", END)

    cp = checkpointer or workflow_checkpointer
    app_graph = workflow.compile(checkpointer=cp)
    return app_graph


async def get_workflow_state(thread_id: str, tenant_id: str) -> Optional[Dict[str, Any]]:
    """Retrieve persisted tenant-scoped workflow state for a conversation thread."""
    tup = await workflow_checkpointer.aget_tuple(
        {"configurable": {"thread_id": thread_id, "tenant_id": tenant_id}}
    )
    return tup.checkpoint if tup else None


async def cleanup_tenant_checkpoints(
    tenant_id: Optional[str] = None, older_than_hours: int = 168
) -> int:
    """Safely prune expired checkpoints within a tenant boundary."""
    return await workflow_checkpointer.cleanup_old_checkpoints(
        tenant_id=tenant_id, older_than_hours=older_than_hours
    )


agent_graph = create_multi_agent_graph()
