import re
from typing import Any, Dict, List, Optional


class HybridLexicalReranker:
    """Lightweight lexical & phrase-alignment reranker (with optional LLM scoring hook).

    Evaluates query-term coverage, exact phrase alignment, and RRF base scores without
    requiring heavy local PyTorch/CrossEncoder model weights in lightweight deployments.
    """

    def __init__(self, confidence_threshold: float = 0.30):
        self.confidence_threshold = confidence_threshold

    @staticmethod
    def _compute_relevance_score(query: str, doc_text: str, base_score: float) -> float:
        """Compute combined score from retrieval prior, term coverage, and phrase match."""
        q_tokens = set(re.findall(r"\b\w+\b", query.lower()))
        if not q_tokens:
            return base_score

        doc_lower = doc_text.lower()
        d_tokens = set(re.findall(r"\b\w+\b", doc_lower))

        overlap = len(q_tokens.intersection(d_tokens)) / len(q_tokens)
        phrase_bonus = 0.25 if query.lower().strip() in doc_lower else 0.0

        final_score = (base_score * 0.5) + (overlap * 0.35) + (phrase_bonus * 0.15)
        return min(1.0, round(final_score, 4))

    def rerank(
        self,
        query: str,
        candidates: List[Dict[str, Any]],
        top_k: int = 3,
        threshold: Optional[float] = None,
    ) -> List[Dict[str, Any]]:
        if not candidates:
            return []

        min_thresh = threshold if threshold is not None else self.confidence_threshold
        scored_candidates = []

        for c in candidates:
            item = c.copy()
            text = f"{item.get('document_title', '')} {item.get('metadata', {}).get('heading', '')} {item.get('content', '')}"
            new_score = self._compute_relevance_score(query, text, item.get("score", 0.5))
            item["score"] = new_score
            item["retrieval_method"] = "reranked"
            if new_score >= min_thresh:
                scored_candidates.append(item)

        scored_candidates.sort(key=lambda x: x["score"], reverse=True)
        return scored_candidates[:top_k]


# Backwards-compatible alias for existing imports/tests
CrossEncoderReranker = HybridLexicalReranker
reranker = HybridLexicalReranker()
