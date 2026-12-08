from datetime import datetime, timezone
from typing import Annotated, Any, Dict, List, Optional
from typing_extensions import TypedDict
from pydantic import BaseModel, Field


def _turn_scoped_list_reducer(
    existing: Optional[List[Dict[str, Any]]],
    update: Optional[List[Dict[str, Any]]],
) -> List[Dict[str, Any]]:
    """Accumulate items within a turn while allowing input_security_node to reset turn state."""
    if update is None:
        return existing or []
    if any(isinstance(item, dict) and item.get("__reset__") for item in update):
        return [
            item
            for item in update
            if not (isinstance(item, dict) and item.get("__reset__"))
        ]
    return [*(existing or []), *update]


class SupervisorDecision(BaseModel):
    """Structured routing output emitted by SupervisorAgent."""

    primary_intent: str
    secondary_intents: List[str] = Field(default_factory=list)
    is_multi_intent: bool = False
    requires_parallel: bool = False
    target_agents: List[str] = Field(default_factory=list)
    confidence: float = Field(default=0.85, ge=0.0, le=1.0)
    routing_reason: str = ""


class AgentHandoff(BaseModel):
    """Structured audit record for transitions between workflow agents."""

    source_agent: str
    target_agent: str
    reason: str
    state_snapshot: Dict[str, Any] = Field(default_factory=dict)
    timestamp: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class _RequiredAgentState(TypedDict):
    """Core required state container preserved for all existing graph callers."""

    tenant_id: str
    conversation_id: Optional[str]
    customer_id: Optional[str]
    customer_email: Optional[str]
    customer_phone_last4: Optional[str]
    query: str
    messages: List[Dict[str, Any]]

    # Routing & Flow
    intent: str
    active_agent: str
    iteration_count: int

    # Retrieved Knowledge & API Data
    retrieved_context: str
    citations: List[Dict[str, Any]]
    api_data: Optional[Any]

    # Quality & Security Evaluations
    retrieval_score: float
    confidence_score: float
    is_safe: bool
    security_violations: List[str]

    # Escalation & Response
    escalated: bool
    escalation_reason: Optional[str]
    final_response: str


class AgentState(_RequiredAgentState, total=False):
    """Extended LangGraph state with multi-intent routing, parallel branches, handoffs, traces, and approvals."""

    # Multi-intent & Structured Supervisor Routing
    secondary_intents: List[str]
    is_multi_intent: bool
    requires_parallel: bool
    target_agents: List[str]
    routing_confidence: float
    routing_reason: str

    # Parallel Branch Fan-out / Fan-in
    branch_agent: str
    branch_intent: str
    parallel_results: Annotated[List[Dict[str, Any]], _turn_scoped_list_reducer]

    # Structured Agent Handoffs & Execution Traces
    handoffs: Annotated[List[Dict[str, Any]], _turn_scoped_list_reducer]
    agent_traces: Annotated[List[Dict[str, Any]], _turn_scoped_list_reducer]
    correlation_id: str
    retry_count: int

    # Token & Cost Accounting
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    estimated_cost_usd: float

    # Tenant Brand & Persona Context
    store_name: str
    assistant_name: str
    bot_tone: str

    # Human-in-the-Loop Approval Gate
    approval_required: bool
    approval_request_id: Optional[str]
    approval_action_type: Optional[str]
