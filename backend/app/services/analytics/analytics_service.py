"""Real tenant analytics aggregation backed by SQL queries and live RAG evaluation reports."""

from __future__ import annotations

from typing import Any, Dict
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation import Conversation, Message
from app.models.evaluation import EvaluationRun
from app.models.knowledge import KnowledgeDocument
from app.models.tenant import Tenant
from app.models.ticket import SupportTicket
from app.services.evaluation.evaluator import rag_evaluator


class AnalyticsService:
    @staticmethod
    async def get_tenant_overview(tenant: Tenant, db: AsyncSession) -> Dict[str, Any]:
        conv_count = (
            await db.execute(
                select(func.count(Conversation.id)).where(Conversation.tenant_id == tenant.id)
            )
        ).scalar_one()

        escalated_count = (
            await db.execute(
                select(func.count(Conversation.id)).where(
                    Conversation.tenant_id == tenant.id,
                    Conversation.status == "ESCALATED",
                )
            )
        ).scalar_one()

        resolved_count = (
            await db.execute(
                select(func.count(Conversation.id)).where(
                    Conversation.tenant_id == tenant.id,
                    Conversation.status == "RESOLVED",
                )
            )
        ).scalar_one()

        open_tickets = (
            await db.execute(
                select(func.count(SupportTicket.id)).where(
                    SupportTicket.tenant_id == tenant.id,
                    SupportTicket.status == "OPEN",
                )
            )
        ).scalar_one()

        knowledge_docs_count = (
            await db.execute(
                select(func.count(KnowledgeDocument.id)).where(KnowledgeDocument.tenant_id == tenant.id)
            )
        ).scalar_one()

        avg_csat = (
            await db.execute(
                select(func.avg(Conversation.csat_rating)).where(
                    Conversation.tenant_id == tenant.id,
                    Conversation.csat_rating.is_not(None),
                )
            )
        ).scalar_one()

        avg_latency = (
            await db.execute(
                select(func.avg(Message.latency_ms)).where(
                    Message.tenant_id == tenant.id,
                    Message.role == "assistant",
                )
            )
        ).scalar_one()

        resolution_rate = round((resolved_count / conv_count) * 100, 1) if conv_count > 0 else 0.0
        escalation_rate = round((escalated_count / conv_count) * 100, 1) if conv_count > 0 else 0.0

        latest_eval_row = (
            await db.execute(
                select(EvaluationRun)
                .where(
                    EvaluationRun.tenant_id == tenant.id,
                    EvaluationRun.run_type == "rag_comparison",
                )
                .order_by(EvaluationRun.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        eval_report = latest_eval_row.metrics if latest_eval_row else rag_evaluator.last_report
        if eval_report is None:
            eval_report = await rag_evaluator.run_benchmark(top_k=3)

        latest_agent_row = (
            await db.execute(
                select(EvaluationRun)
                .where(
                    EvaluationRun.tenant_id == tenant.id,
                    EvaluationRun.run_type == "agent_suite",
                )
                .order_by(EvaluationRun.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()

        return {
            "total_conversations": conv_count,
            "resolved_conversations": resolved_count,
            "escalated_conversations": escalated_count,
            "open_tickets": open_tickets,
            "knowledge_documents": knowledge_docs_count,
            "resolution_rate_percent": resolution_rate,
            "escalation_rate_percent": escalation_rate,
            "average_csat": round(float(avg_csat), 2) if avg_csat is not None else None,
            "average_latency_ms": round(float(avg_latency), 1) if avg_latency is not None else 0.0,
            "rag_precision_at_k": eval_report["precision_at_k"],
            "rag_recall_at_k": eval_report["recall_at_k"],
            "rag_mrr": eval_report["mrr"],
            "rag_evaluation": eval_report,
            "agent_evaluation": latest_agent_row.metrics if latest_agent_row else rag_evaluator.last_agent_report,
            "estimated_monthly_mrr_usd": 249.00 if tenant.plan == "growth" else 99.00,
        }


analytics_service = AnalyticsService()
