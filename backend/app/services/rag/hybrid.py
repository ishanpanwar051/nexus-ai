from typing import Any, Dict, List
from app.services.rag.bm25_retriever import bm25_retriever
from app.services.rag.embeddings import embedding_service
from app.services.rag.vector_store import vector_store


class HybridRetriever:
    def __init__(self, rrf_k: int = 60):
        self.rrf_k = rrf_k  # Standard RRF smoothing constant

    async def retrieve(
        self,
        tenant_id: str,
        query: str,
        top_k: int = 5,
        dense_weight: float = 0.5,
    ) -> List[Dict[str, Any]]:
        """Perform hybrid retrieval using dense Qdrant + sparse BM25 + Reciprocal Rank Fusion."""
        # 1. Sparse BM25 retrieval
        sparse_candidates = bm25_retriever.search(tenant_id=tenant_id, query=query, top_k=top_k * 2)

        # 2. Dense Vector retrieval
        query_vector = await embedding_service.get_embedding(query)
        dense_candidates = await vector_store.search(
            tenant_id=tenant_id,
            query_vector=query_vector,
            top_k=top_k * 2,
        )

        # 3. Reciprocal Rank Fusion (RRF)
        # Key: (document_id, chunk_index) -> fused score
        fused_scores: Dict[tuple, float] = {}
        candidate_map: Dict[tuple, Dict[str, Any]] = {}

        # Process dense ranks
        for rank, item in enumerate(dense_candidates):
            key = (item["document_id"], item["chunk_index"])
            candidate_map[key] = item
            rrf_score = 1.0 / (self.rrf_k + rank + 1)
            fused_scores[key] = fused_scores.get(key, 0.0) + (rrf_score * dense_weight)

        # Process sparse BM25 ranks
        sparse_weight = 1.0 - dense_weight
        for rank, item in enumerate(sparse_candidates):
            key = (item["document_id"], item["chunk_index"])
            if key not in candidate_map:
                candidate_map[key] = item
            rrf_score = 1.0 / (self.rrf_k + rank + 1)
            fused_scores[key] = fused_scores.get(key, 0.0) + (rrf_score * sparse_weight)

        # Sort by fused score descending
        sorted_keys = sorted(fused_scores.keys(), key=lambda k: fused_scores[k], reverse=True)

        results: List[Dict[str, Any]] = []
        max_fused = max(fused_scores.values()) if fused_scores else 1.0

        for key in sorted_keys[:top_k]:
            item = candidate_map[key].copy()
            item["score"] = float(round(fused_scores[key] / max_fused, 4))
            item["retrieval_method"] = "hybrid_rrf"
            results.append(item)

        return results


hybrid_retriever = HybridRetriever()
