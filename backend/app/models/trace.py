import json
from typing import Any, Dict, List, Optional
from sqlalchemy import Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TenantScopedMixin, TimestampMixin, UUIDMixin


class AgentExecutionTrace(Base, UUIDMixin, TenantScopedMixin, TimestampMixin):
    """Complete per-conversation multi-agent execution trace, token usage, cost, and error observability."""

    __tablename__ = "agent_execution_traces"

    conversation_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("conversations.id", ondelete="CASCADE"), nullable=True, index=True
    )
    message_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("messages.id", ondelete="SET NULL"), nullable=True
    )
    correlation_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    primary_intent: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    active_agent: Mapped[str] = mapped_column(String(128), default="", nullable=False)

    llm_provider: Mapped[str] = mapped_column(String(32), default="mock", nullable=False)
    model_name: Mapped[str] = mapped_column(String(64), default="deterministic-mock", nullable=False)
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    estimated_cost_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tool_failure_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    final_confidence: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="success", nullable=False, index=True)
    escalation_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    _agent_sequence_json: Mapped[str] = mapped_column(
        "agent_sequence_json", Text, default="[]", nullable=False
    )
    _handoffs_json: Mapped[str] = mapped_column("handoffs_json", Text, default="[]", nullable=False)
    _tool_calls_json: Mapped[str] = mapped_column(
        "tool_calls_json", Text, default="[]", nullable=False
    )
    _error_details_json: Mapped[str] = mapped_column(
        "error_details_json", Text, default="[]", nullable=False
    )

    __table_args__ = (
        Index("ix_traces_tenant_status_created", "tenant_id", "status", "created_at"),
    )

    @property
    def agent_sequence(self) -> List[Dict[str, Any]]:
        try:
            return json.loads(self._agent_sequence_json or "[]")
        except Exception:
            return []

    @agent_sequence.setter
    def agent_sequence(self, val: List[Dict[str, Any]]) -> None:
        self._agent_sequence_json = json.dumps(val or [])

    @property
    def handoffs(self) -> List[Dict[str, Any]]:
        try:
            return json.loads(self._handoffs_json or "[]")
        except Exception:
            return []

    @handoffs.setter
    def handoffs(self, val: List[Dict[str, Any]]) -> None:
        self._handoffs_json = json.dumps(val or [])

    @property
    def tool_calls(self) -> List[str]:
        try:
            return json.loads(self._tool_calls_json or "[]")
        except Exception:
            return []

    @tool_calls.setter
    def tool_calls(self, val: List[str]) -> None:
        self._tool_calls_json = json.dumps(val or [])

    @property
    def error_details(self) -> List[Dict[str, Any]]:
        try:
            return json.loads(self._error_details_json or "[]")
        except Exception:
            return []

    @error_details.setter
    def error_details(self, val: List[Dict[str, Any]]) -> None:
        self._error_details_json = json.dumps(val or [])
