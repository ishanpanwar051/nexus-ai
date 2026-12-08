import uuid
from typing import Any, Dict, List, Optional
from qdrant_client import QdrantClient
from qdrant_client.http import models as rest
from qdrant_client.http.models import (
    Distance,
    FieldCondition,
    Filter,
    FilterSelector,
    MatchValue,
    PointStruct,
    VectorParams,
)

from app.core.config import settings
from app.core.logging import logger


class QdrantVectorStore:
    def __init__(self):
        self.collection_name = settings.QDRANT_COLLECTION
        self.dimension = settings.EMBEDDING_DIMENSION
        self.client: Optional[QdrantClient] = None
        self._is_local = False
        self._init_client()

    def _init_client(self):
        if settings.USE_IN_MEMORY_VECTOR or not settings.QDRANT_URL:
            logger.info("Initializing in-memory Qdrant client for local/test vector storage.")
            self.client = QdrantClient(":memory:")
            self._is_local = True
        else:
            try:
                self.client = QdrantClient(
                    url=settings.QDRANT_URL,
                    api_key=settings.QDRANT_API_KEY,
                    timeout=5.0,
                )
                self.client.get_collections()
                logger.info("Connected to Qdrant cluster successfully.", url=settings.QDRANT_URL)
            except Exception as e:
                logger.warning("Could not reach Qdrant server, falling back to :memory: client.", error=str(e))
                self.client = QdrantClient(":memory:")
                self._is_local = True

        self._ensure_collection()

    def _ensure_collection(self):
        try:
            collections = self.client.get_collections().collections
            exists = any(c.name == self.collection_name for c in collections)
            if not exists:
                self.client.create_collection(
                    collection_name=self.collection_name,
                    vectors_config=VectorParams(size=self.dimension, distance=Distance.COSINE),
                )
                if not self._is_local:
                    self.client.create_payload_index(
                        collection_name=self.collection_name,
                        field_name="tenant_id",
                        field_schema=rest.PayloadSchemaType.KEYWORD,
                    )
                    self.client.create_payload_index(
                        collection_name=self.collection_name,
                        field_name="document_id",
                        field_schema=rest.PayloadSchemaType.KEYWORD,
                    )
                logger.info(f"Created Qdrant collection '{self.collection_name}' with tenant payload indexes.")
        except Exception as e:
            logger.error("Error ensuring Qdrant collection:", error=str(e))

    async def upsert_chunks(
        self,
        tenant_id: str,
        document_id: str,
        document_title: str,
        chunks: List[Any],
        embeddings: List[List[float]],
    ) -> List[str]:
        """Index chunks with strict tenant_id payload tags."""
        points: List[PointStruct] = []
        point_ids: List[str] = []

        for chunk, embedding in zip(chunks, embeddings):
            point_id = str(uuid.uuid4())
            point_ids.append(point_id)
            payload = {
                "point_id": point_id,
                "tenant_id": tenant_id,
                "document_id": document_id,
                "document_title": document_title,
                "chunk_index": chunk.chunk_index,
                "content": chunk.content,
                "token_count": chunk.token_count,
                "heading": chunk.metadata.get("heading", ""),
                "source_url": chunk.metadata.get("source_url", ""),
            }
            points.append(PointStruct(id=point_id, vector=embedding, payload=payload))

        if points:
            self.client.upsert(collection_name=self.collection_name, points=points)
            logger.info("Upserted points to Qdrant", count=len(points), tenant_id=tenant_id, doc_id=document_id)

        return point_ids

    async def search(
        self,
        tenant_id: str,
        query_vector: List[float],
        top_k: int = 5,
        score_threshold: Optional[float] = None,
    ) -> List[Dict[str, Any]]:

        """Dense vector search strictly isolated to the specified tenant_id."""
        tenant_filter = Filter(
            must=[
                FieldCondition(
                    key="tenant_id",
                    match=MatchValue(value=tenant_id),
                )
            ]
        )

        res = self.client.query_points(
            collection_name=self.collection_name,
            query=query_vector,
            query_filter=tenant_filter,
            limit=top_k,
            score_threshold=score_threshold,
        )

        candidates = []
        for hit in res.points:
            candidates.append({
                "chunk_id": hit.payload.get("point_id", str(hit.id)),
                "document_id": hit.payload.get("document_id"),
                "document_title": hit.payload.get("document_title"),
                "chunk_index": hit.payload.get("chunk_index"),
                "content": hit.payload.get("content"),
                "score": float(hit.score),
                "retrieval_method": "dense",
                "metadata": {
                    "heading": hit.payload.get("heading", ""),
                    "source_url": hit.payload.get("source_url", ""),
                },
            })
        return candidates

    async def delete_document_vectors(self, tenant_id: str, document_id: str):
        """Atomically delete all vectors associated with a document under a tenant."""
        delete_filter = Filter(
            must=[
                FieldCondition(key="tenant_id", match=MatchValue(value=tenant_id)),
                FieldCondition(key="document_id", match=MatchValue(value=document_id)),
            ]
        )
        self.client.delete(
            collection_name=self.collection_name,
            points_selector=FilterSelector(filter=delete_filter),
        )
        logger.info("Deleted document vectors from Qdrant", tenant_id=tenant_id, document_id=document_id)


vector_store = QdrantVectorStore()
