import hashlib
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NexusException, ResourceNotFoundError
from app.core.logging import logger
from app.models.knowledge import DocumentChunk, KnowledgeDocument
from app.schemas.knowledge import DocumentResponse
from app.services.rag.bm25_retriever import bm25_retriever
from app.services.rag.chunking import SemanticChunker
from app.services.rag.compression import context_compressor
from app.services.rag.embeddings import embedding_service
from app.services.rag.hybrid import hybrid_retriever
from app.services.rag.parsers import DocumentParser
from app.services.rag.query_rewriter import query_rewriter
from app.services.rag.reranker import reranker
from app.services.rag.vector_store import vector_store


class RAGService:
    def __init__(self):
        self.chunker = SemanticChunker()

    @staticmethod
    def calculate_hash(content: bytes) -> str:
        return hashlib.sha256(content).hexdigest()

    async def ingest_document(
        self,
        tenant_id: str,
        title: str,
        file_name: str,
        file_type: str,
        content_bytes: bytes,
        db: AsyncSession,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> KnowledgeDocument:
        """Complete ingestion pipeline: parse -> hash -> chunk -> embed -> index -> persist."""
        content_hash = self.calculate_hash(content_bytes)

        # Duplicate detection within tenant
        existing = await db.execute(
            select(KnowledgeDocument).where(
                KnowledgeDocument.tenant_id == tenant_id,
                KnowledgeDocument.content_hash == content_hash,
            )
        )
        duplicate = existing.scalar_one_or_none()
        if duplicate:
            logger.info("Duplicate document detected, returning existing record.", doc_id=duplicate.id)
            return duplicate

        # Parse file bytes to normalized text
        cleaned_text = DocumentParser.parse(content_bytes, file_type)
        if not cleaned_text.strip():
            raise NexusException(status_code=400, detail="Parsed document produced no readable text.")

        # Check if updating an existing title (versioning)
        version = 1
        existing_title = await db.execute(
            select(KnowledgeDocument).where(
                KnowledgeDocument.tenant_id == tenant_id,
                KnowledgeDocument.title == title,
            )
        )
        prev_doc = existing_title.scalar_one_or_none()
        if prev_doc:
            version = prev_doc.version + 1
            # Remove previous version from vector index & BM25
            await self.delete_document(tenant_id, prev_doc.id, db)

        # Create KnowledgeDocument record
        doc = KnowledgeDocument(
            tenant_id=tenant_id,
            title=title,
            file_name=file_name,
            file_type=file_type,
            file_size_bytes=len(content_bytes),
            content_hash=content_hash,
            version=version,
            status="INDEXING",
        )
        doc.metadata_dict = metadata or {}
        db.add(doc)
        await db.flush()

        # Semantic chunking
        chunks = self.chunker.chunk_document(cleaned_text, document_title=title, extra_metadata=metadata)
        if not chunks:
            doc.status = "FAILED"
            await db.commit()
            raise NexusException(status_code=400, detail="Chunking produced 0 chunks.")

        # Generate embeddings
        chunk_texts = [c.content for c in chunks]
        embeddings = await embedding_service.get_embeddings(chunk_texts)

        # Upsert into Qdrant Vector Store
        point_ids = await vector_store.upsert_chunks(
            tenant_id=tenant_id,
            document_id=doc.id,
            document_title=title,
            chunks=chunks,
            embeddings=embeddings,
        )

        # Persist chunks to Relational Store (PostgreSQL / SQLite)
        db_chunks = []
        bm25_docs = []
        for idx, (chunk, point_id) in enumerate(zip(chunks, point_ids)):
            db_chunk = DocumentChunk(
                tenant_id=tenant_id,
                document_id=doc.id,
                chunk_index=chunk.chunk_index,
                content=chunk.content,
                token_count=chunk.token_count,
                embedding_id=point_id,
            )
            db_chunk.metadata_dict = chunk.metadata
            db.add(db_chunk)
            db_chunks.append(db_chunk)

            bm25_docs.append({
                "chunk_id": point_id,
                "document_id": doc.id,
                "document_title": title,
                "chunk_index": chunk.chunk_index,
                "content": chunk.content,
                "metadata": chunk.metadata,
            })

        # Index into tenant BM25 index
        bm25_retriever.index_chunks(tenant_id=tenant_id, chunks=bm25_docs)

        # Finalize document status
        doc.status = "ACTIVE"
        doc.chunk_count = len(chunks)
        await db.commit()
        await db.refresh(doc)

        logger.info(
            "Document successfully indexed into Hybrid RAG",
            tenant_id=tenant_id,
            doc_id=doc.id,
            chunks=len(chunks),
        )
        return doc

    async def delete_document(self, tenant_id: str, document_id: str, db: AsyncSession) -> bool:
        """Remove document completely from Qdrant, BM25, and relational database."""
        # 1. Delete from Qdrant
        await vector_store.delete_document_vectors(tenant_id=tenant_id, document_id=document_id)

        # 2. Delete from BM25
        bm25_retriever.remove_document(tenant_id=tenant_id, document_id=document_id)

        # 3. Delete from DB
        res = await db.execute(
            delete(KnowledgeDocument).where(
                KnowledgeDocument.tenant_id == tenant_id,
                KnowledgeDocument.id == document_id,
            )
        )
        await db.commit()
        return res.rowcount > 0

    async def search_and_retrieve(
        self,
        tenant_id: str,
        query: str,
        chat_history: Optional[List[dict]] = None,
        top_k: int = 5,
        threshold: float = 0.35,
    ) -> Tuple[str, List[Dict[str, Any]], List[Dict[str, Any]]]:
        """Complete RAG retrieval: Query rewrite -> Hybrid RRF -> Reranking -> Compression."""
        # 1. Query Rewriter
        rewritten_query = await query_rewriter.arewrite_query(query, chat_history)

        # 2. Hybrid Retrieval (Dense Qdrant + Sparse BM25 + RRF)
        fused_candidates = await hybrid_retriever.retrieve(
            tenant_id=tenant_id,
            query=rewritten_query,
            top_k=top_k * 2,
        )

        # 3. Cross-Encoder Reranking
        reranked_chunks = reranker.rerank(
            query=rewritten_query,
            candidates=fused_candidates,
            top_k=top_k,
            threshold=threshold,
        )

        # 4. Context Compression & XML formatting
        context_xml, citations = context_compressor.compress_and_format(reranked_chunks)

        return context_xml, citations, reranked_chunks

    async def rehydrate_bm25_from_db(self, db: AsyncSession) -> int:
        """Reload persisted ACTIVE document chunks from SQL into in-memory BM25 indexes on startup."""
        stmt = (
            select(DocumentChunk, KnowledgeDocument.title)
            .join(KnowledgeDocument, DocumentChunk.document_id == KnowledgeDocument.id)
            .where(KnowledgeDocument.status == "ACTIVE")
            .order_by(DocumentChunk.tenant_id, DocumentChunk.document_id, DocumentChunk.chunk_index)
        )
        rows = (await db.execute(stmt)).all()
        if not rows:
            return 0

        by_tenant: Dict[str, List[Dict[str, Any]]] = {}
        for chunk, doc_title in rows:
            if bm25_retriever._tenant_indices.get(chunk.tenant_id, {}).get("docs"):
                continue
            by_tenant.setdefault(chunk.tenant_id, []).append(
                {
                    "chunk_id": chunk.embedding_id or chunk.id,
                    "document_id": chunk.document_id,
                    "document_title": doc_title,
                    "chunk_index": chunk.chunk_index,
                    "content": chunk.content,
                    "metadata": chunk.metadata_dict or {},
                }
            )

        rehydrated = 0
        for tenant_id, tenant_chunks in by_tenant.items():
            bm25_retriever.index_chunks(tenant_id=tenant_id, chunks=tenant_chunks)
            rehydrated += len(tenant_chunks)

        if vector_store._is_local:
            try:
                existing_points = vector_store.client.count(vector_store.collection_name).count
            except Exception:
                existing_points = 0
            if existing_points == 0:
                from types import SimpleNamespace

                by_doc: Dict[tuple, List[Tuple[Any, str]]] = {}
                for chunk, doc_title in rows:
                    by_doc.setdefault((chunk.tenant_id, chunk.document_id, doc_title), []).append(chunk)

                for (t_id, d_id, d_title), doc_chunks in by_doc.items():
                    wrapped = [
                        SimpleNamespace(
                            chunk_index=c.chunk_index,
                            content=c.content,
                            token_count=c.token_count,
                            metadata=c.metadata_dict or {},
                        )
                        for c in doc_chunks
                    ]
                    embs = await embedding_service.get_embeddings([c.content for c in doc_chunks])
                    await vector_store.upsert_chunks(
                        tenant_id=t_id,
                        document_id=d_id,
                        document_title=d_title,
                        chunks=wrapped,
                        embeddings=embs,
                    )

        if rehydrated:
            logger.info("Re-hydrated BM25 sparse indexes from database.", chunks=rehydrated, tenants=len(by_tenant))
        return rehydrated


rag_service = RAGService()
