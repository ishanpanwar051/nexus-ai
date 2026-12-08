import re
from typing import Any, Dict, List, Optional
from rank_bm25 import BM25Okapi


class BM25Retriever:
    def __init__(self):
        # Maps tenant_id -> {"index": BM25Okapi, "docs": List[Dict[str, Any]], "corpus_tokens": List[List[str]]}
        self._tenant_indices: Dict[str, Dict[str, Any]] = {}

    @staticmethod
    def tokenize(text: str) -> List[str]:
        """Simple, fast alphanumeric tokenization."""
        if not text:
            return []
        tokens = re.findall(r"\b\w+\b", text.lower())
        return [t for t in tokens if len(t) > 1]

    def index_chunks(self, tenant_id: str, chunks: List[Dict[str, Any]]):
        """Build or update BM25 index for a tenant."""
        if tenant_id not in self._tenant_indices:
            self._tenant_indices[tenant_id] = {
                "docs": [],
                "corpus_tokens": [],
                "index": None,
            }

        tenant_data = self._tenant_indices[tenant_id]
        tenant_data["docs"].extend(chunks)
        new_tokens = [self.tokenize(c["content"]) for c in chunks]
        tenant_data["corpus_tokens"].extend(new_tokens)

        # Re-initialize BM25Okapi
        if tenant_data["corpus_tokens"]:
            tenant_data["index"] = BM25Okapi(tenant_data["corpus_tokens"])

    def remove_document(self, tenant_id: str, document_id: str):
        """Remove a document's chunks from tenant's BM25 index."""
        if tenant_id not in self._tenant_indices:
            return

        tenant_data = self._tenant_indices[tenant_id]
        remaining_docs = []
        remaining_tokens = []

        for doc, tokens in zip(tenant_data["docs"], tenant_data["corpus_tokens"]):
            if doc.get("document_id") != document_id:
                remaining_docs.append(doc)
                remaining_tokens.append(tokens)

        tenant_data["docs"] = remaining_docs
        tenant_data["corpus_tokens"] = remaining_tokens

        if remaining_tokens:
            tenant_data["index"] = BM25Okapi(remaining_tokens)
        else:
            tenant_data["index"] = None

    def search(self, tenant_id: str, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """Retrieve top_k chunks matching query via BM25."""
        if tenant_id not in self._tenant_indices:
            return []

        tenant_data = self._tenant_indices[tenant_id]
        bm25 = tenant_data.get("index")
        docs = tenant_data.get("docs", [])

        if not bm25 or not docs:
            return []

        query_tokens = self.tokenize(query)
        if not query_tokens:
            return []

        scores = bm25.get_scores(query_tokens)
        
        # Sort by score descending
        ranked_indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)

        results = []
        max_score = max(scores) if len(scores) > 0 and max(scores) > 0 else 1.0

        for i in ranked_indices[:top_k]:
            raw_score = scores[i]
            # When corpus is very small (e.g. N=1 or 2), BM25Okapi IDF can be <= 0.
            # Fall back to term overlap count so matching documents are never dropped.
            doc_tokens = set(tenant_data["corpus_tokens"][i])
            overlap_count = len(set(query_tokens).intersection(doc_tokens))
            if raw_score <= 0.0:
                if overlap_count == 0:
                    continue
                normalized_score = round(overlap_count / max(1, len(query_tokens)), 4)
            else:
                normalized_score = round(raw_score / max_score, 4)

            doc = docs[i].copy()
            doc["score"] = float(normalized_score)
            doc["raw_score"] = float(raw_score)
            doc["retrieval_method"] = "sparse_bm25"
            results.append(doc)

        return results



bm25_retriever = BM25Retriever()
