from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class DocumentCreate(BaseModel):
    title: str
    file_type: str = Field(..., pattern="^(pdf|docx|txt|md|csv|html)$")
    content: str
    metadata: Optional[Dict[str, Any]] = None


class DocumentChunkResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    document_id: str
    chunk_index: int
    content: str
    token_count: int
    metadata: Dict[str, Any]
    created_at: datetime


class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    tenant_id: str
    title: str
    file_name: str
    file_type: str
    file_size_bytes: int
    content_hash: str
    version: int
    status: str
    chunk_count: int
    metadata: Dict[str, Any]
    created_at: datetime
    updated_at: datetime



class DocumentVersionResponse(BaseModel):
    document_id: str
    version: int
    content_hash: str
    chunk_count: int
    status: str
    updated_at: datetime


class RAGSearchResult(BaseModel):
    chunk_id: str
    document_id: str
    document_title: str
    content: str
    score: float
    retrieval_method: str  # "dense", "sparse_bm25", "hybrid_rrf", "reranked"
    metadata: Dict[str, Any] = Field(default_factory=dict)
