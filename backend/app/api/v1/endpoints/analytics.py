from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import RoleChecker, get_current_tenant, get_current_user
from app.core.database import get_db
from app.core.exceptions import ResourceNotFoundError
from app.models.evaluation import EvaluationRun
from app.models.tenant import Tenant
from app.models.trace import AgentExecutionTrace
from app.models.user import User
from app.schemas.common import ApiResponse
from app.services.analytics.analytics_service import analytics_service
from app.services.evaluation.evaluator import rag_evaluator

router = APIRouter(prefix="/analytics", tags=["Analytics & Observability"])


@router.get("/overview", response_model=ApiResponse[Dict[str, Any]])
async def get_analytics_overview(
    current_tenant: Tenant = Depends(get_current_tenant),
    current_user: User = Depends(RoleChecker(["store_owner", "platform_admin", "support_agent"])),
    db: AsyncSession = Depends(get_db),
):
    """Aggregate live SaaS analytics and latest evaluated RAG benchmark metrics."""
    metrics = await analytics_service.get_tenant_overview(current_tenant, db)
    return ApiResponse(data=metrics, message="Analytics calculated successfully.")


@router.post("/evaluate-rag", response_model=ApiResponse[Dict[str, Any]])
async def run_rag_evaluation(
    top_k: int = Query(3, ge=1, le=10),
    current_tenant: Tenant = Depends(get_current_tenant),
    current_user: User = Depends(RoleChecker(["store_owner", "platform_admin"])),
    db: AsyncSession = Depends(get_db),
):
    """Run 4-mode RAG retrieval comparison + routing + security benchmark and persist run."""
    report = await rag_evaluator.run_benchmark(
        top_k=top_k,
        db=db,
        tenant_id=current_tenant.id,
        user_id=current_user.id,
    )
    return ApiResponse(data=report, message="4-mode RAG & guardrail benchmark completed.")


@router.post("/evaluate-agents", response_model=ApiResponse[Dict[str, Any]])
async def run_agent_evaluation_suite(
    current_tenant: Tenant = Depends(get_current_tenant),
    current_user: User = Depends(RoleChecker(["store_owner", "platform_admin"])),
    db: AsyncSession = Depends(get_db),
):
    """Run independent benchmark evaluation across all domain agents and overall E2E system."""
    report = await rag_evaluator.run_agent_suite(
        db=db,
        tenant_id=current_tenant.id,
        user_id=current_user.id,
    )
    return ApiResponse(data=report, message="Per-agent evaluation benchmark suite completed.")


@router.get("/evaluations", response_model=ApiResponse[List[Dict[str, Any]]])
async def list_evaluation_history(
    run_type: Optional[str] = Query(None, description="rag_comparison or agent_suite"),
    limit: int = Query(20, ge=1, le=100),
    current_tenant: Tenant = Depends(get_current_tenant),
    current_user: User = Depends(RoleChecker(["store_owner", "platform_admin", "support_agent"])),
    db: AsyncSession = Depends(get_db),
):
    """Fetch persisted historical benchmark runs for comparative performance tracking."""
    stmt = select(EvaluationRun).where(EvaluationRun.tenant_id == current_tenant.id)
    if run_type:
        stmt = stmt.where(EvaluationRun.run_type == run_type)
    stmt = stmt.order_by(EvaluationRun.created_at.desc()).limit(limit)
    rows = (await db.execute(stmt)).scalars().all()
    return ApiResponse(
        data=[
            {
                "id": r.id,
                "run_type": r.run_type,
                "top_k": r.top_k,
                "duration_ms": r.duration_ms,
                "created_at": r.created_at.isoformat() if r.created_at else None,
                "metrics": r.metrics,
            }
            for r in rows
        ],
        message=f"Found {len(rows)} persisted evaluation runs.",
    )


@router.get("/traces", response_model=ApiResponse[Dict[str, Any]])
async def get_execution_traces(
    status: Optional[str] = Query(None, description="success, escalated, blocked, failed"),
    limit: int = Query(50, ge=1, le=200),
    current_tenant: Tenant = Depends(get_current_tenant),
    current_user: User = Depends(RoleChecker(["store_owner", "support_agent", "platform_admin"])),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve tenant-scoped execution traces and live agent monitoring summary."""
    base_where = AgentExecutionTrace.tenant_id == current_tenant.id

    all_rows = (
        await db.execute(
            select(AgentExecutionTrace)
            .where(base_where)
            .order_by(AgentExecutionTrace.created_at.desc())
        )
    ).scalars().all()

    total_exec = len(all_rows)
    successful_exec = sum(1 for r in all_rows if r.status in ("success", "escalated", "blocked"))
    failed_exec = sum(1 for r in all_rows if r.status == "failed" or r.tool_failure_count > 0)
    escalated_exec = sum(1 for r in all_rows if r.status == "escalated")
    blocked_exec = sum(1 for r in all_rows if r.status == "blocked")
    avg_latency = round(sum(r.total_duration_ms for r in all_rows) / total_exec, 1) if total_exec else 0.0
    total_tokens = sum(r.total_tokens for r in all_rows)
    total_cost = round(sum(r.estimated_cost_usd for r in all_rows), 6)

    agent_stats: Dict[str, Dict[str, Any]] = {}
    recent_errors: List[Dict[str, Any]] = []

    for row in all_rows:
        for step in row.agent_sequence:
            name = step.get("agent_name", "unknown")
            bucket = agent_stats.setdefault(
                name,
                {"agent_name": name, "executions": 0, "total_duration_ms": 0, "retries": 0, "failures": 0},
            )
            bucket["executions"] += 1
            bucket["total_duration_ms"] += int(step.get("duration_ms", 0) or 0)
            bucket["retries"] += int(step.get("retries", 0) or 0)
            bucket["failures"] += int(step.get("tool_failures", 0) or 0)

        for err in row.error_details:
            if len(recent_errors) < 20:
                recent_errors.append(
                    {
                        "trace_id": row.id,
                        "correlation_id": row.correlation_id,
                        "agent": err.get("agent"),
                        "error": err.get("error"),
                        "created_at": row.created_at.isoformat() if row.created_at else None,
                    }
                )

    agent_breakdown = [
        {
            "agent_name": b["agent_name"],
            "executions": b["executions"],
            "avg_latency_ms": round(b["total_duration_ms"] / max(1, b["executions"]), 1),
            "retries": b["retries"],
            "failures": b["failures"],
        }
        for b in sorted(agent_stats.values(), key=lambda x: x["executions"], reverse=True)
    ]

    filtered = [r for r in all_rows if (not status or r.status == status.lower())][:limit]
    trace_items = [
        {
            "id": r.id,
            "conversation_id": r.conversation_id,
            "correlation_id": r.correlation_id,
            "primary_intent": r.primary_intent,
            "active_agent": r.active_agent,
            "llm_provider": r.llm_provider,
            "model_name": r.model_name,
            "prompt_tokens": r.prompt_tokens,
            "completion_tokens": r.completion_tokens,
            "total_tokens": r.total_tokens,
            "estimated_cost_usd": r.estimated_cost_usd,
            "retry_count": r.retry_count,
            "tool_failure_count": r.tool_failure_count,
            "total_duration_ms": r.total_duration_ms,
            "final_confidence": r.final_confidence,
            "status": r.status,
            "escalation_reason": r.escalation_reason,
            "agent_sequence": r.agent_sequence,
            "handoffs": r.handoffs,
            "tool_calls": r.tool_calls,
            "error_details": r.error_details,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in filtered
    ]

    return ApiResponse(
        data={
            "summary": {
                "total_executions": total_exec,
                "successful_executions": successful_exec,
                "failed_executions": failed_exec,
                "escalated_executions": escalated_exec,
                "blocked_executions": blocked_exec,
                "average_latency_ms": avg_latency,
                "total_tokens": total_tokens,
                "estimated_cost_usd": total_cost,
            },
            "agent_breakdown": agent_breakdown,
            "recent_errors": recent_errors,
            "traces": trace_items,
        },
        message="Execution traces retrieved.",
    )


@router.get("/traces/{trace_id}", response_model=ApiResponse[Dict[str, Any]])
async def get_single_execution_trace(
    trace_id: str,
    current_tenant: Tenant = Depends(get_current_tenant),
    current_user: User = Depends(RoleChecker(["store_owner", "support_agent", "platform_admin"])),
    db: AsyncSession = Depends(get_db),
):
    row = (
        await db.execute(
            select(AgentExecutionTrace).where(
                AgentExecutionTrace.tenant_id == current_tenant.id,
                AgentExecutionTrace.id == trace_id,
            )
        )
    ).scalar_one_or_none()
    if not row:
        raise ResourceNotFoundError("AgentExecutionTrace", trace_id)
    return ApiResponse(
        data={
            "id": row.id,
            "conversation_id": row.conversation_id,
            "correlation_id": row.correlation_id,
            "primary_intent": row.primary_intent,
            "active_agent": row.active_agent,
            "llm_provider": row.llm_provider,
            "model_name": row.model_name,
            "total_tokens": row.total_tokens,
            "estimated_cost_usd": row.estimated_cost_usd,
            "total_duration_ms": row.total_duration_ms,
            "final_confidence": row.final_confidence,
            "status": row.status,
            "agent_sequence": row.agent_sequence,
            "handoffs": row.handoffs,
            "tool_calls": row.tool_calls,
            "error_details": row.error_details,
            "created_at": row.created_at.isoformat() if row.created_at else None,
        }
    )
