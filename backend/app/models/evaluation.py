import json
from typing import Any, Dict, Optional
from sqlalchemy import ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TimestampMixin, UUIDMixin


class EvaluationRun(Base, UUIDMixin, TimestampMixin):
    """Persisted historical benchmark run (4-mode RAG comparison & independent per-agent evaluation)."""

    __tablename__ = "evaluation_runs"

    tenant_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=True, index=True
    )
    run_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    top_k: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    triggered_by_user_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)

    _metrics_json: Mapped[str] = mapped_column("metrics_json", Text, default="{}", nullable=False)
    _details_json: Mapped[str] = mapped_column("details_json", Text, default="{}", nullable=False)

    __table_args__ = (
        Index("ix_eval_runs_tenant_type_created", "tenant_id", "run_type", "created_at"),
    )

    @property
    def metrics(self) -> Dict[str, Any]:
        try:
            return json.loads(self._metrics_json or "{}")
        except Exception:
            return {}

    @metrics.setter
    def metrics(self, val: Dict[str, Any]) -> None:
        self._metrics_json = json.dumps(val or {})

    @property
    def details(self) -> Dict[str, Any]:
        try:
            return json.loads(self._details_json or "{}")
        except Exception:
            return {}

    @details.setter
    def details(self, val: Dict[str, Any]) -> None:
        self._details_json = json.dumps(val or {})
