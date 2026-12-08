"""Tenant-scoped persistent LangGraph checkpointer backed by SQLAlchemy (PostgreSQL & SQLite)."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from typing import Any, AsyncIterator, Dict, Optional, Sequence, Tuple
from weakref import WeakKeyDictionary

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import (
    BaseCheckpointSaver,
    ChannelVersions,
    Checkpoint,
    CheckpointMetadata,
    CheckpointTuple,
    get_checkpoint_id,
    get_checkpoint_metadata,
)
from sqlalchemy import delete, desc, select
from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.database import AsyncSessionFactory, Base, engine as default_engine
from app.models.checkpoint import WorkflowCheckpoint, WorkflowCheckpointWrite

UNSCOPED_TENANT = "__unscoped__"


class DatabaseCheckpointSaver(BaseCheckpointSaver):
    """Durable async checkpointer enforcing strict tenant_id isolation."""

    def __init__(self, session_factory=None, engine: Optional[AsyncEngine] = None) -> None:
        super().__init__()
        self._session_factory = session_factory or AsyncSessionFactory
        bound = getattr(self._session_factory, "kw", {}).get("bind") if session_factory else None
        self._engine: AsyncEngine = engine or bound or default_engine
        self._initialized_engine_ids: set[int] = set()
        self._loop_locks: WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Lock] = (
            WeakKeyDictionary()
        )

    def _get_lock(self) -> asyncio.Lock:
        loop = asyncio.get_running_loop()
        lock = self._loop_locks.get(loop)
        if lock is None:
            lock = asyncio.Lock()
            self._loop_locks[loop] = lock
        return lock

    @staticmethod
    def _resolve_scope(config: RunnableConfig) -> Tuple[str, str, str]:
        configurable = config.get("configurable") or {}
        raw_tenant = configurable.get("tenant_id")
        tenant_id = str(raw_tenant).strip() if raw_tenant else UNSCOPED_TENANT
        thread_id = str(configurable.get("thread_id", "")).strip()
        checkpoint_ns = str(configurable.get("checkpoint_ns", "") or "")
        return tenant_id, thread_id, checkpoint_ns

    async def _ensure_tables(self) -> None:
        eng: AsyncEngine = self._engine
        eng_id = id(eng)
        if eng_id in self._initialized_engine_ids:
            return
        async with eng.begin() as conn:
            await conn.run_sync(
                Base.metadata.create_all,
                tables=[
                    WorkflowCheckpoint.__table__,
                    WorkflowCheckpointWrite.__table__,
                ],
                checkfirst=True,
            )
        self._initialized_engine_ids.add(eng_id)

    async def _load_pending_writes(
        self,
        session,
        tenant_id: str,
        thread_id: str,
        checkpoint_ns: str,
        checkpoint_id: str,
    ):
        stmt = (
            select(WorkflowCheckpointWrite)
            .where(
                WorkflowCheckpointWrite.tenant_id == tenant_id,
                WorkflowCheckpointWrite.thread_id == thread_id,
                WorkflowCheckpointWrite.checkpoint_ns == checkpoint_ns,
                WorkflowCheckpointWrite.checkpoint_id == checkpoint_id,
            )
            .order_by(WorkflowCheckpointWrite.idx.asc())
        )
        rows = (await session.execute(stmt)).scalars().all()
        writes = []
        for w in rows:
            val = self.serde.loads_typed((w.value_type, w.value_blob))
            writes.append((w.task_id, w.channel, val))
        return writes

    def _row_to_tuple(self, row: WorkflowCheckpoint, pending_writes) -> CheckpointTuple:
        checkpoint_obj = self.serde.loads_typed((row.checkpoint_type, row.checkpoint_blob))
        metadata_obj = self.serde.loads_typed((row.metadata_type, row.metadata_blob))
        cfg: RunnableConfig = {
            "configurable": {
                "thread_id": row.thread_id,
                "checkpoint_ns": row.checkpoint_ns,
                "checkpoint_id": row.checkpoint_id,
            }
        }
        if row.tenant_id != UNSCOPED_TENANT:
            cfg["configurable"]["tenant_id"] = row.tenant_id

        parent_cfg: Optional[RunnableConfig] = None
        if row.parent_checkpoint_id:
            parent_cfg = {
                "configurable": {
                    "thread_id": row.thread_id,
                    "checkpoint_ns": row.checkpoint_ns,
                    "checkpoint_id": row.parent_checkpoint_id,
                }
            }
            if row.tenant_id != UNSCOPED_TENANT:
                parent_cfg["configurable"]["tenant_id"] = row.tenant_id

        return CheckpointTuple(
            config=cfg,
            checkpoint=checkpoint_obj,
            metadata=metadata_obj,
            parent_config=parent_cfg,
            pending_writes=pending_writes,
        )

    async def aget_tuple(self, config: RunnableConfig) -> Optional[CheckpointTuple]:
        tenant_id, thread_id, checkpoint_ns = self._resolve_scope(config)
        if not thread_id:
            return None
        checkpoint_id = get_checkpoint_id(config)

        async with self._get_lock():
            await self._ensure_tables()
            async with self._session_factory() as session:
                stmt = select(WorkflowCheckpoint).where(
                    WorkflowCheckpoint.tenant_id == tenant_id,
                    WorkflowCheckpoint.thread_id == thread_id,
                    WorkflowCheckpoint.checkpoint_ns == checkpoint_ns,
                )
                if checkpoint_id:
                    stmt = stmt.where(WorkflowCheckpoint.checkpoint_id == checkpoint_id)
                else:
                    stmt = stmt.order_by(
                        desc(WorkflowCheckpoint.created_at),
                        desc(WorkflowCheckpoint.checkpoint_id),
                    ).limit(1)

                row = (await session.execute(stmt)).scalar_one_or_none()
                if not row:
                    return None
                writes = await self._load_pending_writes(
                    session, tenant_id, thread_id, checkpoint_ns, row.checkpoint_id
                )
                return self._row_to_tuple(row, writes)

    async def alist(
        self,
        config: Optional[RunnableConfig],
        *,
        filter: Optional[Dict[str, Any]] = None,
        before: Optional[RunnableConfig] = None,
        limit: Optional[int] = None,
    ) -> AsyncIterator[CheckpointTuple]:
        async with self._get_lock():
            await self._ensure_tables()
            async with self._session_factory() as session:
                stmt = select(WorkflowCheckpoint)
                if config:
                    tenant_id, thread_id, checkpoint_ns = self._resolve_scope(config)
                    stmt = stmt.where(WorkflowCheckpoint.tenant_id == tenant_id)
                    if thread_id:
                        stmt = stmt.where(WorkflowCheckpoint.thread_id == thread_id)
                    stmt = stmt.where(WorkflowCheckpoint.checkpoint_ns == checkpoint_ns)
                    cp_id = get_checkpoint_id(config)
                    if cp_id:
                        stmt = stmt.where(WorkflowCheckpoint.checkpoint_id == cp_id)
                if before:
                    before_id = get_checkpoint_id(before)
                    if before_id:
                        stmt = stmt.where(WorkflowCheckpoint.checkpoint_id < before_id)

                stmt = stmt.order_by(
                    desc(WorkflowCheckpoint.created_at),
                    desc(WorkflowCheckpoint.checkpoint_id),
                )
                if limit is not None:
                    stmt = stmt.limit(limit)

                rows = (await session.execute(stmt)).scalars().all()
                tuples = []
                for row in rows:
                    writes = await self._load_pending_writes(
                        session,
                        row.tenant_id,
                        row.thread_id,
                        row.checkpoint_ns,
                        row.checkpoint_id,
                    )
                    item = self._row_to_tuple(row, writes)
                    if filter:
                        meta = item.metadata or {}
                        if not all(meta.get(k) == v for k, v in filter.items()):
                            continue
                    tuples.append(item)

        for t in tuples:
            yield t

    async def aput(
        self,
        config: RunnableConfig,
        checkpoint: Checkpoint,
        metadata: CheckpointMetadata,
        new_versions: ChannelVersions,
    ) -> RunnableConfig:
        tenant_id, thread_id, checkpoint_ns = self._resolve_scope(config)
        parent_checkpoint_id = get_checkpoint_id(config)
        checkpoint_id = checkpoint["id"]

        cp_type, cp_blob = self.serde.dumps_typed(checkpoint)
        meta_clean = get_checkpoint_metadata(config, metadata)
        meta_type, meta_blob = self.serde.dumps_typed(meta_clean)

        async with self._get_lock():
            await self._ensure_tables()
            async with self._session_factory() as session:
                existing = (
                    await session.execute(
                        select(WorkflowCheckpoint).where(
                            WorkflowCheckpoint.tenant_id == tenant_id,
                            WorkflowCheckpoint.thread_id == thread_id,
                            WorkflowCheckpoint.checkpoint_ns == checkpoint_ns,
                            WorkflowCheckpoint.checkpoint_id == checkpoint_id,
                        )
                    )
                ).scalar_one_or_none()
                if existing:
                    existing.checkpoint_type = cp_type
                    existing.checkpoint_blob = cp_blob
                    existing.metadata_type = meta_type
                    existing.metadata_blob = meta_blob
                    existing.parent_checkpoint_id = parent_checkpoint_id
                else:
                    row = WorkflowCheckpoint(
                        tenant_id=tenant_id,
                        thread_id=thread_id,
                        checkpoint_ns=checkpoint_ns,
                        checkpoint_id=checkpoint_id,
                        parent_checkpoint_id=parent_checkpoint_id,
                        checkpoint_type=cp_type,
                        checkpoint_blob=cp_blob,
                        metadata_type=meta_type,
                        metadata_blob=meta_blob,
                    )
                    session.add(row)
                await session.commit()

        next_cfg: RunnableConfig = {
            "configurable": {
                "thread_id": thread_id,
                "checkpoint_ns": checkpoint_ns,
                "checkpoint_id": checkpoint_id,
            }
        }
        if tenant_id != UNSCOPED_TENANT:
            next_cfg["configurable"]["tenant_id"] = tenant_id
        return next_cfg

    async def aput_writes(
        self,
        config: RunnableConfig,
        writes: Sequence[Tuple[str, Any]],
        task_id: str,
        task_path: str = "",
    ) -> None:
        tenant_id, thread_id, checkpoint_ns = self._resolve_scope(config)
        checkpoint_id = config["configurable"]["checkpoint_id"]

        async with self._get_lock():
            await self._ensure_tables()
            async with self._session_factory() as session:
                for idx, (channel, value) in enumerate(writes):
                    v_type, v_blob = self.serde.dumps_typed(value)
                    existing = (
                        await session.execute(
                            select(WorkflowCheckpointWrite).where(
                                WorkflowCheckpointWrite.tenant_id == tenant_id,
                                WorkflowCheckpointWrite.thread_id == thread_id,
                                WorkflowCheckpointWrite.checkpoint_ns == checkpoint_ns,
                                WorkflowCheckpointWrite.checkpoint_id == checkpoint_id,
                                WorkflowCheckpointWrite.task_id == task_id,
                                WorkflowCheckpointWrite.idx == idx,
                            )
                        )
                    ).scalar_one_or_none()
                    if existing:
                        existing.channel = channel
                        existing.value_type = v_type
                        existing.value_blob = v_blob
                        existing.task_path = task_path
                    else:
                        session.add(
                            WorkflowCheckpointWrite(
                                tenant_id=tenant_id,
                                thread_id=thread_id,
                                checkpoint_ns=checkpoint_ns,
                                checkpoint_id=checkpoint_id,
                                task_id=task_id,
                                idx=idx,
                                channel=channel,
                                value_type=v_type,
                                value_blob=v_blob,
                                task_path=task_path,
                            )
                        )
                await session.commit()

    async def adelete_thread(
        self, thread_id: str, tenant_id: Optional[str] = None
    ) -> None:
        scope_tenant = str(tenant_id).strip() if tenant_id else UNSCOPED_TENANT
        async with self._get_lock():
            await self._ensure_tables()
            async with self._session_factory() as session:
                await session.execute(
                    delete(WorkflowCheckpointWrite).where(
                        WorkflowCheckpointWrite.tenant_id == scope_tenant,
                        WorkflowCheckpointWrite.thread_id == thread_id,
                    )
                )
                await session.execute(
                    delete(WorkflowCheckpoint).where(
                        WorkflowCheckpoint.tenant_id == scope_tenant,
                        WorkflowCheckpoint.thread_id == thread_id,
                    )
                )
                await session.commit()

    async def cleanup_old_checkpoints(
        self,
        tenant_id: Optional[str] = None,
        older_than_hours: int = 168,
    ) -> int:
        """Delete expired checkpoints safely within tenant scope (or across tenants for scheduled GC)."""
        cutoff = datetime.now(timezone.utc) - timedelta(hours=older_than_hours)
        async with self._get_lock():
            await self._ensure_tables()
            async with self._session_factory() as session:
                cp_stmt = delete(WorkflowCheckpoint).where(
                    WorkflowCheckpoint.created_at < cutoff
                )
                write_stmt = delete(WorkflowCheckpointWrite).where(
                    WorkflowCheckpointWrite.created_at < cutoff
                )
                if tenant_id:
                    cp_stmt = cp_stmt.where(WorkflowCheckpoint.tenant_id == tenant_id)
                    write_stmt = write_stmt.where(
                        WorkflowCheckpointWrite.tenant_id == tenant_id
                    )
                await session.execute(write_stmt)
                res = await session.execute(cp_stmt)
                await session.commit()
                return int(res.rowcount or 0)

    def get_tuple(self, config: RunnableConfig) -> Optional[CheckpointTuple]:
        raise NotImplementedError("Use async aget_tuple for DatabaseCheckpointSaver.")

    def put(
        self,
        config: RunnableConfig,
        checkpoint: Checkpoint,
        metadata: CheckpointMetadata,
        new_versions: ChannelVersions,
    ) -> RunnableConfig:
        raise NotImplementedError("Use async aput for DatabaseCheckpointSaver.")

    def put_writes(
        self,
        config: RunnableConfig,
        writes: Sequence[Tuple[str, Any]],
        task_id: str,
        task_path: str = "",
    ) -> None:
        raise NotImplementedError("Use async aput_writes for DatabaseCheckpointSaver.")


workflow_checkpointer = DatabaseCheckpointSaver()
