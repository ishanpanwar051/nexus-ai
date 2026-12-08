import hashlib
import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from app.services.agents.state import AgentState
from app.services.llm.llm_client import llm_client
from app.services.rag.rag_service import rag_service
from app.services.security.injection_detector import injection_detector
from app.services.shopify.client import ShopifyClient


def _extract_order_num_from_text(text: str) -> Optional[str]:
    if not text:
        return None
    explicit = re.search(r"(?:#|\border\s*#?)\s*(\d{4,6})\b", text, flags=re.IGNORECASE)
    if explicit:
        return explicit.group(1)
    for m in re.finditer(r"\b(\d{4,6})\b", text):
        prefix = text[max(0, m.start() - 25):m.start()].lower()
        if any(cue in prefix for cue in ("phone", "last 4", "ending in", "ends with")):
            continue
        return m.group(1)
    return None


def _extract_phone_last4_from_text(text: str, excluded_order_num: Optional[str] = None) -> Optional[str]:
    if not text:
        return None
    explicit = re.search(r"(?:phone|last\s*4|ending\s+in|ends\s+with)\D{0,15}(\d{4})\b", text, flags=re.IGNORECASE)
    if explicit:
        return explicit.group(1)
    for m in re.finditer(r"\b(\d{4})\b", text):
        candidate = m.group(1)
        if candidate != excluded_order_num:
            return candidate
    return None


def _extract_order_context(query: str, state: AgentState) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """Resolve order_number, customer_email, and phone_last4 across the current message and recent history."""
    order_num = _extract_order_num_from_text(query)
    email_m = re.search(r"[\w\.-]+@[\w\.-]+\.\w+", query)
    customer_email = email_m.group(0) if email_m else None
    phone_last4 = _extract_phone_last4_from_text(query, excluded_order_num=order_num)

    recent_messages = list(reversed((state.get("messages") or [])[-8:]))
    for msg in recent_messages:
        content = str(msg.get("content", ""))
        if not order_num:
            order_num = _extract_order_num_from_text(content)
        if not customer_email and msg.get("role") == "customer":
            prev_email = re.search(r"[\w\.-]+@[\w\.-]+\.\w+", content)
            if prev_email:
                customer_email = prev_email.group(0)
        if not phone_last4 and msg.get("role") == "customer":
            phone_last4 = _extract_phone_last4_from_text(content, excluded_order_num=order_num)
        if order_num and (customer_email or phone_last4):
            break

    customer_email = customer_email or state.get("customer_email")
    phone_last4 = phone_last4 or state.get("customer_phone_last4")
    return order_num, customer_email, phone_last4


class OrderSupportAgent:
    @staticmethod
    async def process(state: AgentState) -> Dict[str, Any]:
        query = state["query"]
        tenant_id = state["tenant_id"]

        order_num, customer_email, phone_last4 = _extract_order_context(query, state)

        if not order_num:
            return {
                "final_response": "I would be happy to check your order status! Could you please provide your **Order Number** (e.g. #1001) along with your **email address** or the **last 4 digits of your phone number**?",
                "confidence_score": 0.85,
                "retrieved_context": "",
                "citations": [],
            }

        if not customer_email and not phone_last4:
            return {
                "final_response": f"I found reference to Order #{order_num}. To protect your private order information, please verify your **email address** or the **last 4 digits of your phone number** associated with this purchase.",
                "confidence_score": 0.85,
                "retrieved_context": "",
                "citations": [],
            }

        # Perform verified lookup
        shopify = ShopifyClient(tenant_id=tenant_id)
        verified, order, msg = await shopify.verify_and_get_order(
            order_number=order_num,
            email=customer_email,
            phone_last4=phone_last4,
        )

        if not verified or not order:
            return {
                "final_response": f"Verification failed for Order #{order_num}: {msg} If you believe this is an error, I can connect you directly with a human support agent.",
                "confidence_score": 0.45,
                "retrieved_context": "",
                "citations": [],
                "escalated": False,
            }

        # Format verified response without leaking internal/mock labels
        items_desc = ", ".join(f"{item.quantity}x {item.title}" for item in order.line_items)
        tracking_info = "Your order is currently processing and has not shipped yet."
        if order.fulfillments:
            f = order.fulfillments[0]
            tracking_info = f"It has shipped via **{f.tracking_company or 'Carrier'}** with tracking number: [{f.tracking_number}]({f.tracking_url or '#'}) (Status: {f.status})."

        source_label = "Verified via Shopify" if order.source == "shopify_admin_api" else "Verified Store Order"
        dest = ", ".join(p for p in [order.shipping_address.get("city", ""), order.shipping_address.get("province", "")] if p) or "On file"

        response_text = (
            f"Here are the verified details for **Order #{order.order_number}**:\n\n"
            f"- **Items**: {items_desc}\n"
            f"- **Order Total**: ${order.total_price} {order.currency}\n"
            f"- **Fulfillment Status**: {order.fulfillment_status.replace('_', ' ').title()}\n"
            f"- **Tracking**: {tracking_info}\n"
            f"- **Destination**: {dest}\n\n"
            f"*({source_label})*"
        )

        return {
            "final_response": response_text,
            "confidence_score": 0.98,
            "retrieved_context": f"Order {order.order_number} {items_desc} {tracking_info}",
            "citations": [{"document_title": f"Order #{order.order_number}", "chunk_index": 0, "snippet": tracking_info}],
            "api_data": order.model_dump(),
        }


class ProductInformationAgent:
    @staticmethod
    def _resolve_followup_query(query: str, messages: List[Dict[str, Any]]) -> str:
        """Resolve multi-turn product pronouns or option follow-ups using prior chat history."""
        if not messages:
            return query
        q_lower = query.lower()
        followup_markers = (
            "it", "this", "that", "they", "them", "its", "what colors", "which color",
            "what sizes", "which size", "how much", "price", "in stock", "available",
            "options", "variants", "cheaper", "compare",
        )
        if not any(m in q_lower for m in followup_markers):
            return query

        recent_titles: List[str] = []
        prior_customer_product_q: Optional[str] = None
        for msg in reversed(messages[-6:]):
            content = str(msg.get("content", ""))
            if msg.get("role") == "assistant" and not recent_titles:
                found_headings = re.findall(r"^###\s+(.+)$", content, flags=re.MULTILINE)
                if found_headings:
                    recent_titles.extend(found_headings[:2])
                else:
                    found_bold = re.findall(r"\*\*([^*]{4,60})\*\*", content)
                    filtered_bold = [
                        b for b in found_bold
                        if not any(k in b.lower() for k in ("variants", "stock", "order #", "price", "total", "status"))
                    ]
                    if filtered_bold:
                        recent_titles.extend(filtered_bold[:2])
            elif msg.get("role") == "customer" and not prior_customer_product_q and len(content.split()) >= 2:
                prior_customer_product_q = content
            if recent_titles and prior_customer_product_q:
                break

        if recent_titles:
            return f"{' '.join(recent_titles)} {query}"
        if prior_customer_product_q:
            return f"{prior_customer_product_q} {query}"
        return query

    @classmethod
    async def process(cls, state: AgentState) -> Dict[str, Any]:
        query = state["query"]
        tenant_id = state["tenant_id"]
        store_name = state.get("store_name") or "Our Store"
        assistant_name = state.get("assistant_name") or "Aria"
        messages = state.get("messages") or []
        shopify = ShopifyClient(tenant_id=tenant_id)

        products = []
        sku_match = re.search(r"\b([A-Za-z]{2,}[A-Za-z0-9]*(?:-[A-Za-z0-9]+)+)\b", query)
        if sku_match:
            sku_product = await shopify.get_product_by_sku(sku_match.group(1))
            if sku_product:
                products = [sku_product]

        effective_query = query
        if not products and messages:
            rewritten = await llm_client.rewrite_query(query, messages)
            effective_query = (rewritten or cls._resolve_followup_query(query, messages)).strip()

        if not products:
            products = await shopify.search_products(effective_query)
        if not products and effective_query != query:
            products = await shopify.search_products(query)
        if not products:
            products = await shopify.get_all_products()

        if not products:
            return {
                "final_response": "I couldn't find any products in our store matching your request. Would you like me to check our general catalog or connect you with support?",
                "confidence_score": 0.50,
                "retrieved_context": "",
                "citations": [],
            }

        top_products = products[:4]
        lines = ["Here are the matching products currently in our catalog:\n"]
        catalog_context_lines = []
        citations = []
        for p in top_products:
            variant_bullets = "\n".join(
                f"  - **{v.title}** — ${v.price} ({v.inventory_quantity} in stock, SKU: `{v.sku}`)"
                if v.available
                else f"  - **{v.title}** — ${v.price} (Out of Stock, SKU: `{v.sku}`)"
                for v in p.variants[:8]
            )
            variant_desc = ", ".join(
                f"{v.title} (${v.price} - {v.inventory_quantity} in stock, SKU: {v.sku})"
                if v.available
                else f"{v.title} (${v.price} - Out of Stock, SKU: {v.sku})"
                for v in p.variants
            )
            safe_title = injection_detector.sanitize_untrusted_text(p.title)
            safe_desc = injection_detector.sanitize_untrusted_text(p.description)
            lines.append(f"### {safe_title}\n{safe_desc}\n**Options & Availability:**\n{variant_bullets}\n")
            catalog_context_lines.append(
                f"Title: {safe_title} | Vendor: {p.vendor} | Type: {p.product_type} | "
                f"Description: {safe_desc} | Variants: {variant_desc}"
            )
            citations.append(
                {
                    "document_title": p.title,
                    "chunk_index": 0,
                    "snippet": f"{p.title}: {variant_desc[:160]}",
                }
            )

        lines.append("\nLet me know if you'd like sizing help or details on any specific option!")
        fallback_text = "\n".join(lines)
        catalog_context = "\n".join(catalog_context_lines)

        llm_reply = await llm_client.synthesize_product_answer(
            query=query,
            products_context=catalog_context,
            chat_history=messages,
            store_name=store_name,
            assistant_name=assistant_name,
        )
        response_text = llm_reply or fallback_text

        return {
            "final_response": response_text,
            "confidence_score": 0.95,
            "retrieved_context": catalog_context,
            "citations": citations,
            "api_data": [p.model_dump() for p in top_products],
        }


class PolicyRetrievalAgent:
    @staticmethod
    async def process(state: AgentState, domain_hint: str = "") -> Dict[str, Any]:
        query = state["query"]
        tenant_id = state["tenant_id"]
        store_name = state.get("store_name") or "Our Store"
        assistant_name = state.get("assistant_name") or "Aria"

        search_query = f"{domain_hint} {query}".strip()
        context_xml, citations, chunks = await rag_service.search_and_retrieve(
            tenant_id=tenant_id,
            query=search_query,
            chat_history=state.get("messages"),
            top_k=3,
        )

        if not chunks:
            return {
                "final_response": "I checked our store knowledge base, but I couldn't find specific documentation covering your question. Would you like me to connect you with our human support team?",
                "confidence_score": 0.35,
                "retrieved_context": "",
                "citations": [],
            }

        top_chunk = chunks[0]
        clean_content = top_chunk["content"].replace("#", "").strip()
        doc_title = top_chunk.get("document_title", "Store Policy")

        llm_reply = await llm_client.synthesize_rag_answer(
            query=query,
            context_xml=context_xml,
            chat_history=state.get("messages"),
            store_name=store_name,
            assistant_name=assistant_name,
        )
        final_response = llm_reply or (
            f"According to our **{doc_title}**:\n\n"
            f"{clean_content}\n\n"
            f"*(Source: {doc_title})*"
        )

        return {
            "final_response": final_response,
            "confidence_score": round(max(0.70, top_chunk.get("score", 0.70)), 2),
            "retrieved_context": context_xml,
            "citations": citations,
        }


class ReturnRefundAgent:
    """Resolution & policy-validation gate that creates HITL approval proposals for sensitive actions."""

    @staticmethod
    def detect_actionable_request(query: str, messages: Optional[List[Dict[str, Any]]] = None) -> Optional[str]:
        q = query.lower()
        has_order_num = bool(_extract_order_num_from_text(q))
        explicit_action = any(
            phrase in q
            for phrase in (
                "refund my", "issue a refund", "process a refund", "give me a refund",
                "want a refund", "request a refund", "please refund", "refund order",
                "cancel my order", "cancel order", "want to cancel", "please cancel",
                "replace my", "send a replacement", "request a replacement", "replacement for order",
            )
        )
        # Check prior turn if customer is supplying verification email/phone in response to an approval prompt
        combined_history = " ".join(str(m.get("content", "")).lower() for m in (messages or [])[-4:])
        prior_action_prompt = bool(messages) and (
            "for merchant approval" in combined_history or "queue a" in combined_history
        )
        if not (has_order_num or explicit_action or prior_action_prompt):
            return None

        source_text = q if (has_order_num or explicit_action) else f"{combined_history} {q}"
        if any(tok in source_text for tok in ("cancel", "cancellation")):
            return "CANCEL_ORDER"
        if any(tok in source_text for tok in ("replace", "replacement")):
            return "REPLACEMENT"
        if any(tok in source_text for tok in ("refund", "money back", "return")):
            return "REFUND"
        return None

    @classmethod
    async def process(cls, state: AgentState) -> Dict[str, Any]:
        query = state["query"]
        tenant_id = state["tenant_id"]
        messages = state.get("messages") or []
        action_type = cls.detect_actionable_request(query, messages=messages)

        # Step 1: Always run RAG policy validation first
        policy_result = await PolicyRetrievalAgent.process(
            state, domain_hint="Return Refund Cancellation Replacement Policy Warranty"
        )
        if not action_type:
            return policy_result

        # Step 2: Resolve order verification across current turn + prior history
        order_num, customer_email, phone_last4 = _extract_order_context(query, state)

        if not order_num:
            return {
                "final_response": (
                    f"{policy_result.get('final_response', '')}\n\n"
                    f"To submit a **{action_type.replace('_', ' ').title()}** request for merchant approval, "
                    "please share your **Order Number** (e.g. `#1001`) and **email address** (or last 4 digits of your phone)."
                ).strip(),
                "confidence_score": max(0.8, policy_result.get("confidence_score", 0.7)),
                "retrieved_context": policy_result.get("retrieved_context", ""),
                "citations": policy_result.get("citations", []),
                "approval_required": False,
            }

        if not customer_email and not phone_last4:
            return {
                "final_response": (
                    f"Before I can queue a **{action_type.replace('_', ' ').title()}** request for **Order #{order_num}**, "
                    "please verify your **email address** or the **last 4 digits of your phone number**."
                ),
                "confidence_score": 0.85,
                "retrieved_context": policy_result.get("retrieved_context", ""),
                "citations": policy_result.get("citations", []),
                "approval_required": False,
            }

        shopify = ShopifyClient(tenant_id=tenant_id)
        verified, order, msg = await shopify.verify_and_get_order(
            order_number=order_num,
            email=customer_email,
            phone_last4=phone_last4,
        )
        if not verified or not order:
            return {
                "final_response": f"Verification failed for Order #{order_num}: {msg} I cannot submit a {action_type.lower()} request without verified ownership.",
                "confidence_score": 0.45,
                "retrieved_context": policy_result.get("retrieved_context", ""),
                "citations": policy_result.get("citations", []),
                "approval_required": False,
            }

        # Step 3: Build HITL Approval Proposal (NEVER auto-execute refund/cancel without merchant approval)
        conv_key = state.get("conversation_id") or "direct"
        idem_key = hashlib.sha256(
            f"{tenant_id}:{conv_key}:{action_type}:{order.order_number}".encode("utf-8")
        ).hexdigest()[:40]

        policy_validation = {
            "policy_checked": bool(policy_result.get("citations")),
            "citations": policy_result.get("citations", []),
            "policy_summary": (policy_result.get("final_response") or "")[:400],
        }
        proposal = {
            "requested_action": action_type,
            "order_number": order.order_number,
            "customer_email": order.customer_email,
            "amount": order.total_price,
            "currency": order.currency,
            "reason": query[:500],
            "idempotency_key": idem_key,
            "policy_validation": policy_validation,
            "payload": order.model_dump(),
        }

        response_text = (
            f"I have verified **Order #{order.order_number}** (`${order.total_price} {order.currency}`) and reviewed our store policy.\n\n"
            f"Because **{action_type.replace('_', ' ')}** is a protected financial/fulfillment operation, I have submitted a **Human-in-the-Loop Approval Request** (`Status: PENDING`) for our merchant team to review.\n\n"
            f"- **Action**: {action_type}\n"
            f"- **Order**: #{order.order_number}\n"
            f"- **Amount**: ${order.total_price} {order.currency}\n"
            f"- **Idempotency Reference**: `{idem_key[:12]}`\n\n"
            "No refund or cancellation has been processed automatically yet—you will be updated as soon as a merchant reviewer approves or responds."
        )

        return {
            "final_response": response_text,
            "confidence_score": 0.96,
            "retrieved_context": policy_result.get("retrieved_context", ""),
            "citations": policy_result.get("citations", []),
            "approval_required": True,
            "approval_action_type": action_type,
            "api_data": {"order": order.model_dump(), "approval_proposal": proposal},
        }


class HumanEscalationAgent:
    @staticmethod
    async def process(state: AgentState) -> Dict[str, Any]:
        reason = state.get("escalation_reason") or "Customer requested human assistance"
        response_text = (
            "I have escalated your request to our customer support team. "
            "A support ticket has been created and our team will review the conversation history and follow up with you promptly. "
            "Thank you for your patience!"
        )
        return {
            "final_response": response_text,
            "escalated": True,
            "escalation_reason": reason,
            "confidence_score": 1.0,
        }


class GeneralInquiryAgent:
    @staticmethod
    async def process(state: AgentState) -> Dict[str, Any]:
        query = state["query"]
        lower = query.lower()
        now = datetime.now()
        current_time_str = now.strftime("%I:%M %p")
        current_date_str = now.strftime("%A, %d %B %Y")
        store_name = state.get("store_name") or "Velocita Bikes"
        assistant_name = state.get("assistant_name") or "Aria"

        llm_reply = await llm_client.generate_general_answer(
            query=query,
            store_name=store_name,
            current_time_str=current_time_str,
            current_date_str=current_date_str,
            chat_history=state.get("messages"),
            assistant_name=assistant_name,
        )
        if llm_reply:
            return {
                "final_response": llm_reply,
                "confidence_score": 0.98,
                "retrieved_context": "",
                "citations": [],
            }

        if any(w in lower for w in ["time", "clock"]):
            response_text = (
                f"The current time is **{current_time_str}** ({current_date_str}).\n\n"
                "How can I help you with order tracking, store policies, or product recommendations today?"
            )
        elif any(w in lower for w in ["date", "today"]):
            response_text = (
                f"Today's date is **{current_date_str}**.\n\n"
                "Let me know if you'd like to track an order or ask about our products and policies."
            )
        elif any(w in lower for w in ["hour", "timing", "open", "close"]):
            response_text = (
                "Our online store is **open 24/7** so you can browse and place orders anytime.\n\n"
                "Our live customer support team is available **Monday through Saturday, 9:00 AM – 8:00 PM**."
            )
        else:
            response_text = (
                f"Hello! I'm **{assistant_name}**, welcome to **{store_name}** support.\n\n"
                "I can help you with:\n"
                "- **Order tracking & status** (e.g., *Where is order #1001?*)\n"
                "- **Shipping, returns & exchanges**\n"
                "- **Product options, pricing & stock availability**\n"
                "- **Connecting with a human support specialist**"
            )

        return {
            "final_response": response_text,
            "confidence_score": 0.98,
            "retrieved_context": "",
            "citations": [],
        }
