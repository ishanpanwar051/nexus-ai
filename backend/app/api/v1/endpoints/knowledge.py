from typing import List, Optional
from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import RoleChecker, get_current_tenant, get_current_user
from app.core.database import get_db
from app.core.exceptions import ResourceNotFoundError
from app.models.knowledge import KnowledgeDocument
from app.models.tenant import Tenant
from app.models.user import User
from app.schemas.common import ApiResponse, PaginatedResponse, PaginationMeta
from app.schemas.knowledge import (
    DocumentCreate,
    DocumentResponse,
    RAGSearchResult,
)
from app.services.rag.rag_service import rag_service

router = APIRouter(prefix="/knowledge", tags=["Knowledge Base Management"])


@router.post("/upload", response_model=ApiResponse[DocumentResponse], status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    title: Optional[str] = Form(None),
    current_tenant: Tenant = Depends(get_current_tenant),
    current_user: User = Depends(RoleChecker(["store_owner", "platform_admin"])),
    db: AsyncSession = Depends(get_db),
):
    """Upload and ingest a document (PDF, DOCX, TXT, MD, CSV, HTML) into the tenant's hybrid RAG."""
    content_bytes = await file.read()
    filename = file.filename or "uploaded_file.txt"
    doc_title = title or filename
    file_type = filename.split(".")[-1].lower() if "." in filename else "txt"

    doc = await rag_service.ingest_document(
        tenant_id=current_tenant.id,
        title=doc_title,
        file_name=filename,
        file_type=file_type,
        content_bytes=content_bytes,
        db=db,
    )
    return ApiResponse(
        data=DocumentResponse.model_validate(doc),
        message=f"Document '{doc_title}' ingested and indexed successfully.",
    )


@router.post("/text", response_model=ApiResponse[DocumentResponse], status_code=status.HTTP_201_CREATED)
async def ingest_raw_text(
    data: DocumentCreate,
    current_tenant: Tenant = Depends(get_current_tenant),
    current_user: User = Depends(RoleChecker(["store_owner", "platform_admin"])),
    db: AsyncSession = Depends(get_db),
):
    """Directly ingest formatted text or markdown policies into the knowledge base."""
    content_bytes = data.content.encode("utf-8")
    doc = await rag_service.ingest_document(
        tenant_id=current_tenant.id,
        title=data.title,
        file_name=f"{data.title}.{data.file_type}",
        file_type=data.file_type,
        content_bytes=content_bytes,
        db=db,
        metadata=data.metadata,
    )
    return ApiResponse(
        data=DocumentResponse.model_validate(doc),
        message=f"Policy document '{data.title}' indexed successfully.",
    )


@router.get("/documents", response_model=PaginatedResponse[DocumentResponse])
async def list_documents(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    current_tenant: Tenant = Depends(get_current_tenant),
    current_user: User = Depends(RoleChecker(["store_owner", "support_agent", "platform_admin"])),
    db: AsyncSession = Depends(get_db),
):
    """List all knowledge base documents for the current tenant."""
    offset = (page - 1) * limit
    query = (
        select(KnowledgeDocument)
        .where(KnowledgeDocument.tenant_id == current_tenant.id)
        .offset(offset)
        .limit(limit)
        .order_by(KnowledgeDocument.created_at.desc())
    )
    result = await db.execute(query)
    docs = list(result.scalars().all())

    from sqlalchemy import func
    total = (
        await db.execute(
            select(func.count(KnowledgeDocument.id)).where(KnowledgeDocument.tenant_id == current_tenant.id)
        )
    ).scalar_one()

    total_pages = (total + limit - 1) // limit if total > 0 else 1
    return PaginatedResponse(
        data=[DocumentResponse.model_validate(d) for d in docs],
        pagination=PaginationMeta(total=total, page=page, limit=limit, total_pages=total_pages),
    )


@router.delete("/documents/{document_id}", response_model=ApiResponse[None])
async def delete_document(
    document_id: str,
    current_tenant: Tenant = Depends(get_current_tenant),
    current_user: User = Depends(RoleChecker(["store_owner", "platform_admin"])),
    db: AsyncSession = Depends(get_db),
):
    """Delete a document from Qdrant, BM25, and PostgreSQL. It will never appear in subsequent retrievals."""
    deleted = await rag_service.delete_document(current_tenant.id, document_id, db)
    if not deleted:
        raise ResourceNotFoundError("KnowledgeDocument", document_id)
    return ApiResponse(data=None, message="Document completely expunged from all vector and lexical indexes.")


@router.get("/search", response_model=ApiResponse[List[RAGSearchResult]])
async def test_search(
    q: str = Query(..., min_length=2),
    top_k: int = Query(5, ge=1, le=20),
    current_tenant: Tenant = Depends(get_current_tenant),
    current_user: User = Depends(RoleChecker(["store_owner", "support_agent", "platform_admin"])),
):
    """Diagnostic endpoint to inspect hybrid retrieval, RRF scores, and reranked outputs."""
    _, _, ranked_chunks = await rag_service.search_and_retrieve(
        tenant_id=current_tenant.id,
        query=q,
        top_k=top_k,
    )
    results = [
        RAGSearchResult(
            chunk_id=c.get("chunk_id", ""),
            document_id=c.get("document_id", ""),
            document_title=c.get("document_title", ""),
            content=c.get("content", ""),
            score=c.get("score", 0.0),
            retrieval_method=c.get("retrieval_method", "hybrid_rrf"),
            metadata=c.get("metadata", {}),
        )
        for c in ranked_chunks
    ]
    return ApiResponse(data=results, message=f"Retrieved {len(results)} chunks.")
