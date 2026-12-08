import re
from typing import List, Optional

from app.services.llm.llm_client import llm_client


class QueryRewriter:
    @staticmethod
    def rewrite_query(current_query: str, chat_history: Optional[List[dict]] = None) -> str:
        """Resolve pronouns and append conversational context for improved retrieval."""
        if not chat_history:
            return current_query.strip()

        # Check for coreferential pronouns
        pronouns = [" it ", " this ", " that ", " they ", " these ", " those "]
        has_pronoun = any(p in f" {current_query.lower()} " for p in pronouns)

        if has_pronoun and len(chat_history) >= 2:
            # Look back at last assistant or customer message to find candidate subjects
            prev_msg = chat_history[-1].get("content", "")
            # Look for quoted phrases, capitalized titles, or SKUs
            candidates = re.findall(r'"([^"]+)"', prev_msg) or re.findall(r"\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*\b", prev_msg)
            if candidates:
                context_subject = candidates[0]
                return f"{current_query.strip()} (Context: {context_subject})"

        return current_query.strip()

    @classmethod
    async def arewrite_query(cls, current_query: str, chat_history: Optional[List[dict]] = None) -> str:
        """Rewrite query with live LLM when enabled, falling back to deterministic heuristic."""
        if chat_history and llm_client.is_live_enabled:
            rewritten = await llm_client.rewrite_query(current_query, chat_history)
            if rewritten:
                return rewritten.strip()
        return cls.rewrite_query(current_query, chat_history)


query_rewriter = QueryRewriter()
