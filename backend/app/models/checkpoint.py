from typing import Optional
from sqlalchemy import Index, Integer, LargeBinary, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TimestampMixin, UUIDMixin


class WorkflowCheckpoint(Base, UUIDMixin, TimestampMixin):
    """Tenant-scoped persistent LangGraph workflow checkpoint."""

    __tablename__ = "workflow_checkpoints"

    tenant_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    thread_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    checkpoint_ns: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    checkpoint_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    parent_checkpoint_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)

    checkpoint_type: Mapped[str] = mapped_column(String(32), nullable=False)
    checkpoint_blob: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    metadata_type: Mapped[str] = mapped_column(String(32), nullable=False)
    metadata_blob: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)

    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "thread_id",
            "checkpoint_ns",
            "checkpoint_id",
            name="uq_workflow_checkpoints_scope",
        ),
        Index(
            "ix_workflow_checkpoints_tenant_thread_created",
            "tenant_id",
            "thread_id",
            "created_at",
        ),
    )


class WorkflowCheckpointWrite(Base, UUIDMixin, TimestampMixin):
    """Tenant-scoped pending channel writes associated with a LangGraph checkpoint."""

    __tablename__ = "workflow_checkpoint_writes"

    tenant_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    thread_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    checkpoint_ns: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    checkpoint_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    task_id: Mapped[str] = mapped_column(String(128), nullable=False)
    idx: Mapped[int] = mapped_column(Integer, nullable=False)
    channel: Mapped[str] = mapped_column(String(255), nullable=False)
    value_type: Mapped[str] = mapped_column(String(32), nullable=False)
    value_blob: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    task_path: Mapped[str] = mapped_column(String(255), default="", nullable=False)

    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "thread_id",
            "checkpoint_ns",
            "checkpoint_id",
            "task_id",
            "idx",
            name="uq_workflow_checkpoint_writes_scope",
        ),
        Index(
            "ix_workflow_checkpoint_writes_tenant_thread",
            "tenant_id",
            "thread_id",
            "checkpoint_id",
        ),
    )
