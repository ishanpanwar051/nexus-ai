import time
import uuid
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import ResourceNotFoundError
from app.core.logging import correlation_id_ctx, logger
from app.core.telemetry import (
    conversation_counter,
    escalation_counter,
    llm_latency_histogram,
    tracer,
)
from app.models.audit import SecurityEvent
from app.models.conversation import Conversation, Message
from app.models.tenant import Tenant
from app.models.ticket import SupportTicket
from app.models.trace import AgentExecutionTrace
from app.services.agents.state import AgentState
from app.services.agents.workflow import agent_graph
from app.services.approval_service import approval_service
from app.services.llm.llm_client import llm_client
from app.services.security.pii_scrubber import pii_scrubber


class ConversationService:
    @staticmethod
    async def create_conversation(
        tenant_id: str,
        customer_email: Optional[str] = None,
        channel: str = "widget",
        db: AsyncSession = None,
    ) -> Conversation:
        conv = Conversation(
            tenant_id=tenant_id,
            customer_email=customer_email,
            channel=channel,
            status="ACTIVE",
        )
        db.add(conv)
        await db.commit()
        await db.refresh(conv)
        conv.messages = []
        return conv

    @staticmethod
    async def get_conversation(
        tenant_id: str,
        conversation_id: str,
        db: AsyncSession,
    ) -> Conversation:
        query = (
            select(Conversation)
            .options(selectinload(Conversation.messages))
            .where(
                Conversation.tenant_id == tenant_id,
                Conversation.id == conversation_id,
            )
        )
        result = await db.execute(query)
        conv = result.scalar_one_or_none()
        if not conv:
            raise ResourceNotFoundError("Conversation", conversation_id)
        return conv

    @staticmethod
    async def process_customer_message(
        tenant_id: str,
        conversation_id: str,
        content: str,
        customer_email: Optional[str],
        db: AsyncSession,
    ) -> Tuple[Message, Conversation]:
        conv = await ConversationService.get_conversation(tenant_id, conversation_id, db)

        # Capture prior transcript cleanly in chronological order before appending current message
        prior_messages = [
            {"role": m.role, "content": m.content}
            for m in sorted(conv.messages, key=lambda msg: msg.created_at)
        ]

        # Resolve tenant brand & assistant identity cleanly without falling back to wrong store branding
        tenant_row = (
            await db.execute(select(Tenant).where(Tenant.id == tenant_id))
        ).scalar_one_or_none()
        t_settings = (tenant_row.settings or {}) if tenant_row else {}
        store_name = (tenant_row.name if tenant_row and tenant_row.name else "Our Store").strip()
        assistant_name = str(t_settings.get("assistant_name") or "Aria").strip()
        bot_tone = str(t_settings.get("bot_tone") or "friendly_professional").strip()

        # 1. Commit customer message before running graph so checkpointer writes never hit SQLite lock contention
        cust_msg = Message(
            tenant_id=tenant_id,
            conversation_id=conv.id,
            role="customer",
            content=content,
        )
        db.add(cust_msg)
        await db.commit()

        start_time = time.perf_counter()
        corr_id = correlation_id_ctx.get() or f"corr_{uuid.uuid4().hex[:12]}"

        # Build initial LangGraph AgentState
        initial_state: AgentState = {
            "tenant_id": tenant_id,
            "conversation_id": conv.id,
            "customer_id": conv.customer_id,
            "customer_email": customer_email or conv.customer_email,
            "customer_phone_last4": None,
            "query": content,
            "messages": prior_messages,
            "store_name": store_name,
            "assistant_name": assistant_name,
            "bot_tone": bot_tone,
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
            "correlation_id": corr_id,
        }

        # Tenant-scoped thread config for durable workflow checkpointer
        config = {"configurable": {"thread_id": conv.id, "tenant_id": tenant_id}}

        # Execute Multi-Agent Graph under OpenTelemetry span
        with tracer.start_as_current_span("conversation.process_message") as span:
            span.set_attribute("tenant.id", tenant_id)
            span.set_attribute("conversation.id", conv.id)
            span.set_attribute("correlation.id", corr_id)
            final_state = await agent_graph.ainvoke(initial_state, config=config)

        duration_ms = int((time.perf_counter() - start_time) * 1000)
        usage_snap = llm_client.get_usage_snapshot()
        conversation_counter.add(1, {"tenant_id": tenant_id})
        llm_latency_histogram.record(duration_ms, {"tenant_id": tenant_id})

        response_content = final_state.get("final_response", "I am here to help.")
        citations = final_state.get("citations", [])
        is_escalated = final_state.get("escalated", False)

        # 1b. Persist tenant-scoped SecurityEvent if input guardrails blocked a threat
        if not final_state.get("is_safe", True):
            violations = final_state.get("security_violations") or ["PROMPT_INJECTION"]
            sec_evt = SecurityEvent(
                tenant_id=tenant_id,
                event_type=str(violations[0])[:100],
                severity="HIGH",
                raw_payload_snippet=pii_scrubber.redact_sensitive_for_logs(content)[:500],
                mitigation_taken="BLOCKED",
            )
            db.add(sec_evt)

        # 2. Check if Human Escalation triggered -> provision SupportTicket
        if is_escalated and conv.status != "ESCALATED":
            conv.status = "ESCALATED"
            ticket = SupportTicket(
                tenant_id=tenant_id,
                conversation_id=conv.id,
                customer_email=customer_email or conv.customer_email or "guest@store.com",
                subject=f"Escalation: {content[:60]}...",
                description=f"Auto-escalated by AI Agent.\nReason: {final_state.get('escalation_reason')}\nLast query: {content}",
                priority="HIGH",
                status="OPEN",
                escalation_reason=final_state.get("escalation_reason", "LOW_CONFIDENCE"),
            )
            db.add(ticket)

        # 2b. Check if Human-in-the-Loop Approval is required -> idempotently queue ApprovalRequest
        approval_req_id: Optional[str] = None
        if final_state.get("approval_required"):
            api_payload = final_state.get("api_data") or {}
            proposal = api_payload.get("approval_proposal")
            if not proposal and isinstance(api_payload.get("branches"), dict):
                for branch_val in api_payload["branches"].values():
                    if isinstance(branch_val, dict) and branch_val.get("approval_proposal"):
                        proposal = branch_val["approval_proposal"]
                        break
            if isinstance(proposal, dict):
                sensitive_ops = await approval_service.get_sensitive_actions(tenant_id, db)
                action_name = str(proposal.get("requested_action", "REFUND")).upper()
                if action_name in sensitive_ops:
                    approval_obj, _ = await approval_service.create_approval_request(
                        tenant_id=tenant_id,
                        requested_action=action_name,
                        idempotency_key=proposal["idempotency_key"],
                        reason=proposal.get("reason", content[:500]),
                        order_number=proposal.get("order_number"),
                        customer_email=proposal.get("customer_email") or customer_email or conv.customer_email,
                        amount=proposal.get("amount"),
                        currency=proposal.get("currency", "USD"),
                        conversation_id=conv.id,
                        requested_by_agent=final_state.get("active_agent") or "return_agent",
                        policy_validation=proposal.get("policy_validation"),
                        payload=proposal.get("payload"),
                        db=db,
                    )
                    approval_req_id = approval_obj.id

        # 3. Save assistant message
        asst_msg = Message(
            tenant_id=tenant_id,
            conversation_id=conv.id,
            role="assistant",
            content=response_content,
            latency_ms=duration_ms,
        )
        asst_msg.citations = citations
        asst_msg.metadata_dict = {
            "intent": final_state.get("intent"),
            "secondary_intents": final_state.get("secondary_intents", []),
            "is_multi_intent": final_state.get("is_multi_intent", False),
            "target_agents": final_state.get("target_agents", []),
            "routing_confidence": final_state.get("routing_confidence"),
            "active_agent": final_state.get("active_agent"),
            "confidence": final_state.get("confidence_score"),
            "escalated": is_escalated,
            "approval_required": bool(approval_req_id),
            "approval_request_id": approval_req_id,
            "approval_action_type": final_state.get("approval_action_type"),
            "handoffs": final_state.get("handoffs", []),
            "retry_count": final_state.get("retry_count", 0),
            "correlation_id": corr_id,
            "tokens": usage_snap.get("total_tokens", 0),
            "estimated_cost_usd": usage_snap.get("estimated_cost_usd", 0.0),
            "api_data": final_state.get("api_data"),
        }
        db.add(asst_msg)
        await db.flush()

        # 4. Record full AgentExecutionTrace for observability (strictly without raw PII/secrets)
        agent_seq = final_state.get("agent_traces", [])
        tool_calls_flat: List[str] = []
        tool_failure_count = 0
        error_details: List[Dict[str, Any]] = []
        for step in agent_seq:
            for tc in step.get("tool_calls") or []:
                tool_calls_flat.append(str(tc))
            tool_failure_count += int(step.get("tool_failures", 0) or 0)
            if step.get("error"):
                error_details.append({"agent": step.get("agent_name"), "error": str(step.get("error"))[:240]})

        if is_escalated:
            escalation_counter.add(1, {"tenant_id": tenant_id})

        if not final_state.get("is_safe", True):
            trace_status = "blocked"
        elif error_details:
            trace_status = "failed"
        elif is_escalated:
            trace_status = "escalated"
        else:
            trace_status = "success"

        trace_row = AgentExecutionTrace(
            tenant_id=tenant_id,
            conversation_id=conv.id,
            message_id=asst_msg.id,
            correlation_id=corr_id,
            primary_intent=final_state.get("intent") or "SECURITY_BLOCKED",
            active_agent=final_state.get("active_agent") or "security_input_agent",
            llm_provider=usage_snap.get("provider", "mock"),
            model_name=usage_snap.get("model", "deterministic-mock"),
            prompt_tokens=usage_snap.get("prompt_tokens", 0),
            completion_tokens=usage_snap.get("completion_tokens", 0),
            total_tokens=usage_snap.get("total_tokens", 0),
            estimated_cost_usd=usage_snap.get("estimated_cost_usd", 0.0),
            retry_count=int(final_state.get("retry_count", 0) or 0),
            tool_failure_count=tool_failure_count,
            total_duration_ms=duration_ms,
            final_confidence=float(final_state.get("confidence_score", 0.5) or 0.5),
            status=trace_status,
            escalation_reason=final_state.get("escalation_reason"),
        )
        trace_row.agent_sequence = agent_seq
        trace_row.handoffs = final_state.get("handoffs", [])
        trace_row.tool_calls = tool_calls_flat
        trace_row.error_details = error_details
        db.add(trace_row)

        logger.info(
            "Conversation turn traced.",
            tenant_id=tenant_id,
            conversation_id=conv.id,
            correlation_id=corr_id,
            intent=trace_row.primary_intent,
            active_agent=trace_row.active_agent,
            status=trace_status,
            duration_ms=duration_ms,
            total_tokens=trace_row.total_tokens,
        )

        await db.commit()
        await db.refresh(asst_msg)
        await db.refresh(conv)

        return asst_msg, conv

    @staticmethod
    async def submit_csat(
        tenant_id: str,
        conversation_id: str,
        rating: int,
        db: AsyncSession,
    ) -> Conversation:
        conv = await ConversationService.get_conversation(tenant_id, conversation_id, db)
        conv.csat_rating = rating
        conv.status = "RESOLVED"
        await db.commit()
        await db.refresh(conv)
        return conv

    @staticmethod
    async def list_conversations(
        tenant_id: str,
        page: int,
        limit: int,
        db: AsyncSession,
    ) -> Tuple[List[Conversation], int]:
        offset = (page - 1) * limit
        query = (
            select(Conversation)
            .where(Conversation.tenant_id == tenant_id)
            .offset(offset)
            .limit(limit)
            .order_by(Conversation.updated_at.desc())
        )
        result = await db.execute(query)
        convs = list(result.scalars().all())

        total = (
            await db.execute(
                select(func.count(Conversation.id)).where(Conversation.tenant_id == tenant_id)
            )
        ).scalar_one()

        return convs, total


conversation_service = ConversationService()
