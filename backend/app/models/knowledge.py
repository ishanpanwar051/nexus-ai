import json
from datetime import datetime, timezone
from typing import TYPE_CHECKING, List, Optional
from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, UUIDMixin, TimestampMixin, TenantScopedMixin

if TYPE_CHECKING:
    from app.models.tenant import Tenant


class KnowledgeDocument(Base, UUIDMixin, TimestampMixin, TenantScopedMixin):
    __tablename__ = "knowledge_documents"

    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tenants.id", ondelete="CASCADE"), index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_type: Mapped[str] = mapped_column(String(20), nullable=False)  # pdf, docx, txt, md, csv, html
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)  # SHA-256
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(
        String(50), default="PENDING", index=True, nullable=False
    )  # PENDING, INDEXING, ACTIVE, FAILED, ARCHIVED
    chunk_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    _metadata_json: Mapped[str] = mapped_column("metadata_json", Text, default="{}", nullable=False)

    tenant: Mapped["Tenant"] = relationship("Tenant", back_populates="knowledge_documents")
    chunks: Mapped[List["DocumentChunk"]] = relationship(
        "DocumentChunk", back_populates="document", cascade="all, delete-orphan"
    )

    @property
    def metadata_dict(self) -> dict:
        try:
            return json.loads(self._metadata_json)
        except Exception:
            return {}

    @metadata_dict.setter
    def metadata_dict(self, val: dict):
        self._metadata_json = json.dumps(val or {})


class DocumentChunk(Base, UUIDMixin, TenantScopedMixin):
    __tablename__ = "document_chunks"

    tenant_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    document_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("knowledge_documents.id", ondelete="CASCADE"), index=True, nullable=False
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    token_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    embedding_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    _metadata_json: Mapped[str] = mapped_column("metadata_json", Text, default="{}", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )

    document: Mapped["KnowledgeDocument"] = relationship("KnowledgeDocument", back_populates="chunks")

    @property
    def metadata_dict(self) -> dict:
        try:
            return json.loads(self._metadata_json)
        except Exception:
            return {}

    @metadata_dict.setter
    def metadata_dict(self, val: dict):
        self._metadata_json = json.dumps(val or {})
