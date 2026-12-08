import re
from typing import Any, Dict, List, Optional
from app.services.agents.state import AgentHandoff, AgentState, SupervisorDecision
from app.services.llm.llm_client import llm_client

INTENT_AGENT_MAPPING: Dict[str, str] = {
    "HUMAN_ESCALATION": "escalation_agent",
    "ORDER_SUPPORT": "order_agent",
    "RETURN_REFUND": "return_agent",
    "SHIPPING_POLICY": "shipping_agent",
    "PRODUCT_INFO": "product_agent",
    "GENERAL_INQUIRY": "general_agent",
    "KNOWLEDGE_RETRIEVAL": "retrieval_agent",
}


class SupervisorAgent:
    """Orchestrator that performs structured intent classification and delegates sequentially or in parallel."""

    @staticmethod
    def classify_decision(
        query: str,
        chat_history: Optional[List[Dict[str, Any]]] = None,
    ) -> SupervisorDecision:
        """Deterministic multi-intent classifier with multi-turn context awareness."""
        q = query.lower().strip()
        recent_history = (chat_history or [])[-4:]
        recent_text = " ".join(str(m.get("content", "")).lower() for m in recent_history)

        # 1. Human Escalation Intent (exclusive, never parallelized)
        human_triggers = [
            "human", "representative", "agent", "real person", "speak to someone",
            "manager", "operator", "talk to support", "escalate",
        ]
        if any(h in q for h in human_triggers):
            return SupervisorDecision(
                primary_intent="HUMAN_ESCALATION",
                secondary_intents=[],
                is_multi_intent=False,
                requires_parallel=False,
                target_agents=["escalation_agent"],
                confidence=0.96,
                routing_reason="Customer requested escalation to a human specialist.",
            )

        return_keywords = [
            "return", "returns", "refund", "refunds", "exchange", "exchanges",
            "money back", "damaged", "wrong size", "warranty", "cancel order",
            "cancel my order", "replacement",
        ]
        shipping_keywords = [
            "how long", "shipping", "delivery", "postage", "international",
            "carrier", "overnight", "fedex", "ups", "usps", "transit time",
        ]
        has_return_kw = any(re.search(rf"\b{re.escape(k)}\b", q) for k in return_keywords)
        # Avoid matching plain "shipping address" as shipping policy unless other shipping terms exist
        q_without_ship_addr = re.sub(r"\bshipping\s+address\b", "", q)
        has_shipping_kw = any(re.search(rf"\b{re.escape(k)}\b", q_without_ship_addr) for k in shipping_keywords)

        # Order Support Intent (Order numbers or explicit order-tracking queries)
        order_match = re.search(r"(?:#|\border\s*#?)\d{4,6}\b|\b\d{4,6}\b", q)
        tracking_keywords = ["track", "tracking", "status of my", "where is my", "fulfillment", "shipped"]
        has_tracking_kw = any(re.search(rf"\b{re.escape(k)}\b", q) for k in tracking_keywords)
        has_order_word = bool(re.search(r"\border\b", q))
        has_order = bool(
            order_match
            or has_tracking_kw
            or (has_order_word and not has_return_kw and not has_shipping_kw)
        )

        # Product Info Intent
        product_keywords = [
            "product", "products", "catalog", "item", "items", "bike", "road bike",
            "strada", "apex", "corsa", "aero", "gravel", "helmet", "bottle",
            "daypack", "shirt", "jersey", "jacket", "tool", "kit", "sweater", "bag",
            "recommend", "compare", "price", "material", "in stock", "available",
            "cost", "color", "colour", "colors", "colours", "size", "sizes",
            "variant", "variants", "small", "medium", "large", "xl", "sku",
        ]
        raw_product_kw = any(re.search(rf"\b{re.escape(k)}\b", q) for k in product_keywords) or bool(
            re.search(r"\b(?:under|below|over|above)\s*\$\d+", q)
        )
        explicit_product_ask = any(
            re.search(rf"\b{re.escape(k)}\b", q)
            for k in [
                "product", "products", "catalog", "recommend", "compare", "price",
                "cost", "in stock", "available", "color", "colour", "colors",
                "colours", "variant", "variants", "material", "size", "sizes", "sku",
                "another bike", "different bike", "information about", "info about",
                "tell me about", "how much",
            ]
        ) or bool(re.search(r"\b(?:under|below|over|above)\s*\$\d+", q))

        candidates: List[str] = []
        if has_order:
            candidates.append("ORDER_SUPPORT")
        if has_return_kw:
            candidates.append("RETURN_REFUND")
        if has_shipping_kw:
            candidates.append("SHIPPING_POLICY")
        if raw_product_kw and (not candidates or explicit_product_ask):
            candidates.append("PRODUCT_INFO")

        # Multi-turn follow-up resolution when current turn carries verification details or pronouns
        if not candidates and recent_text:
            has_email_or_phone = bool(
                re.search(r"[\w\.-]+@[\w\.-]+\.\w+", q)
                or re.search(r"(?:phone|last\s*4|ends\s+with|ending\s+in)\D{0,15}\d{4}\b", q)
            )
            prior_asked_verification = any(
                tok in recent_text
                for tok in ("verify your", "email address", "last 4 digits", "order number", "order #")
            )
            if has_email_or_phone and prior_asked_verification:
                if any(tok in recent_text for tok in ("refund", "cancel_order", "cancel", "replacement", "approval")):
                    candidates.append("RETURN_REFUND")
                else:
                    candidates.append("ORDER_SUPPORT")

        if not candidates and recent_text:
            prior_was_product = any(
                tok in recent_text
                for tok in ("variants", "in stock", "out of stock", "sku:", "matching products", "catalog")
            )
            product_followup_cues = (
                "it", "this", "that", "they", "them", "cheaper", "options",
                "details", "sizing", "does it", "is it", "what about", "any other",
            )
            if prior_was_product and any(re.search(rf"\b{re.escape(c)}\b", q) for c in product_followup_cues):
                candidates.append("PRODUCT_INFO")

        # General Inquiry Intent (only when no transactional/catalog/policy intent matched)
        general_keywords = [
            "time", "clock", "date", "today", "hello", "hi", "hey",
            "who are you", "hours", "store timing", "open", "close",
        ]
        if not candidates and any(re.search(rf"\b{re.escape(k)}\b", q) for k in general_keywords):
            candidates.append("GENERAL_INQUIRY")

        if not candidates:
            candidates.append("KNOWLEDGE_RETRIEVAL")

        primary = candidates[0]
        secondary = candidates[1:]
        target_agents = [INTENT_AGENT_MAPPING[i] for i in candidates]
        is_multi = len(candidates) > 1
        reason = (
            f"Multi-intent parallel routing across {', '.join(candidates)}"
            if is_multi
            else f"Single-intent routing to {INTENT_AGENT_MAPPING[primary]}"
        )
        confidence = 0.88 if candidates[0] != "KNOWLEDGE_RETRIEVAL" else 0.72

        return SupervisorDecision(
            primary_intent=primary,
            secondary_intents=secondary,
            is_multi_intent=is_multi,
            requires_parallel=is_multi,
            target_agents=target_agents,
            confidence=confidence,
            routing_reason=reason,
        )

    @staticmethod
    def classify_intent(query: str) -> str:
        """Deterministic keyword/pattern intent classifier (used offline and as fallback)."""
        return SupervisorAgent.classify_decision(query).primary_intent

    async def aclassify_intent(
        self,
        query: str,
        chat_history: Optional[List[Dict[str, Any]]] = None,
    ) -> str:
        """Classify single intent using live LLM when configured, falling back to deterministic classifier."""
        llm_intent = await llm_client.classify_intent(query=query, chat_history=chat_history)
        if llm_intent:
            return llm_intent
        return self.classify_decision(query, chat_history=chat_history).primary_intent

    async def aclassify_decision(
        self,
        query: str,
        chat_history: Optional[List[Dict[str, Any]]] = None,
    ) -> SupervisorDecision:
        """Classify single or multi-intent query into structured SupervisorDecision."""
        deterministic = self.classify_decision(query, chat_history=chat_history)
        llm_decision = await llm_client.classify_intent_decision(
            query=query, chat_history=chat_history
        )
        if llm_decision:
            primary = llm_decision["primary_intent"]
            secondary = llm_decision.get("secondary_intents", [])
            intents = [primary, *secondary]
            target_agents = [INTENT_AGENT_MAPPING.get(i, "retrieval_agent") for i in intents]
            is_multi = len(intents) > 1 and primary != "HUMAN_ESCALATION"
            return SupervisorDecision(
                primary_intent=primary,
                secondary_intents=secondary,
                is_multi_intent=is_multi,
                requires_parallel=is_multi,
                target_agents=target_agents,
                confidence=llm_decision.get("confidence", 0.9),
                routing_reason=llm_decision.get("routing_reason", "LLM structured decision"),
            )
        return deterministic

    async def route(self, state: AgentState) -> Dict[str, Any]:
        query = state["query"]
        iteration_count = state.get("iteration_count", 0) + 1
        decision = await self.aclassify_decision(query, chat_history=state.get("messages"))

        # Guard against multi-branch loops late in reasoning iterations
        requires_parallel = decision.requires_parallel and iteration_count <= 2
        target_agents = decision.target_agents if requires_parallel else [decision.target_agents[0]]
        active_agent = "parallel_orchestrator" if requires_parallel else target_agents[0]

        handoffs = [
            AgentHandoff(
                source_agent="supervisor_node",
                target_agent=target,
                reason=decision.routing_reason,
                state_snapshot={
                    "primary_intent": decision.primary_intent,
                    "is_multi_intent": decision.is_multi_intent,
                    "requires_parallel": requires_parallel,
                    "iteration_count": iteration_count,
                },
            ).model_dump()
            for target in target_agents
        ]

        return {
            "intent": decision.primary_intent,
            "secondary_intents": decision.secondary_intents,
            "is_multi_intent": decision.is_multi_intent and requires_parallel,
            "requires_parallel": requires_parallel,
            "target_agents": target_agents,
            "routing_confidence": decision.confidence,
            "routing_reason": decision.routing_reason,
            "active_agent": active_agent,
            "iteration_count": iteration_count,
            "handoffs": handoffs,
        }


supervisor_agent = SupervisorAgent()
