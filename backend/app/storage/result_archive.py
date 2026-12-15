"""ResultArchiveRepository: stores human-approved deliverables in PostgreSQL + pgvector."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any

from pgvector.sqlalchemy import Vector
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import JSON, DateTime, Float, Integer, String, desc, select, text
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.core.config import get_settings
from app.storage.template_store import (
    EMBEDDING_DIM,
    compute_deterministic_embedding,
    normalize_psycopg_url,
)

logger = logging.getLogger(__name__)


class ArchiveBase(DeclarativeBase):
    """SQLAlchemy base for approved Result Archive table."""


class ResultArchiveORM(ArchiveBase):
    """Approved final deliverables persisted in PostgreSQL + pgvector."""

    __tablename__ = "result_archive"

    archive_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    run_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    brief_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    event_name: Mapped[str] = mapped_column(String(512), nullable=False, default="")
    language: Mapped[str] = mapped_column(String(16), nullable=False, default="vi")
    artifacts_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    approved_by: Mapped[str] = mapped_column(String(128), nullable=False, default="human")
    approval_notes: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    total_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_cost_usd: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    embedding: Mapped[list[float] | None] = mapped_column(Vector(EMBEDDING_DIM), nullable=True)
    approved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC)
    )


class ResultArchiveRecord(BaseModel):
    """Pydantic model for an approved Result Archive record."""

    model_config = ConfigDict(extra="forbid")

    archive_id: str = Field(..., min_length=1)
    run_id: str = Field(..., min_length=1)
    brief_hash: str | None = None
    event_name: str = ""
    language: str = "vi"
    artifacts_json: list[dict[str, Any]] = Field(default_factory=list)
    approved_by: str = "human"
    approval_notes: str | None = None
    total_tokens: int = Field(default=0, ge=0)
    total_cost_usd: float = Field(default=0.0, ge=0.0)
    embedding: list[float] | None = None
    approved_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class ResultArchiveRepository:
    """PostgreSQL + pgvector archive for human-approved runs, with safe unit-test fallback."""

    def __init__(
        self,
        database_url: str | None = None,
        *,
        allow_fallback: bool = True,
    ) -> None:
        raw_url = database_url or get_settings().database_url
        self._database_url = normalize_psycopg_url(raw_url)
        self._allow_fallback = allow_fallback
        self._engine: AsyncEngine | None = None
        self._session_factory: async_sessionmaker | None = None
        self._using_fallback = False
        self._memory_store: dict[str, ResultArchiveRecord] = {}

    @property
    def using_fallback(self) -> bool:
        """True when repository fell back to in-memory store because PostgreSQL was unavailable."""
        return self._using_fallback

    async def initialize(self) -> bool:
        """Ensure pgvector extension and result_archive table exist in PostgreSQL."""
        try:
            self._engine = create_async_engine(self._database_url, pool_pre_ping=True)
            self._session_factory = async_sessionmaker(self._engine, expire_on_commit=False)
            async with self._engine.begin() as conn:
                await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
                await conn.run_sync(ArchiveBase.metadata.create_all)
            self._using_fallback = False
            return True
        except Exception as exc:
            await self.close()
            if not self._allow_fallback:
                raise
            logger.warning(
                "ResultArchive DB unavailable (%s); using in-memory fallback store.",
                exc,
            )
            self._using_fallback = True
            return False

    async def close(self) -> None:
        """Dispose SQLAlchemy engine cleanly."""
        if self._engine is not None:
            await self._engine.dispose()
            self._engine = None
            self._session_factory = None

    @staticmethod
    def _orm_to_record(row: ResultArchiveORM) -> ResultArchiveRecord:
        emb = [float(x) for x in row.embedding] if row.embedding is not None else None
        return ResultArchiveRecord(
            archive_id=row.archive_id,
            run_id=row.run_id,
            brief_hash=row.brief_hash,
            event_name=row.event_name,
            language=row.language,
            artifacts_json=list(row.artifacts_json or []),
            approved_by=row.approved_by,
            approval_notes=row.approval_notes,
            total_tokens=row.total_tokens,
            total_cost_usd=row.total_cost_usd,
            embedding=emb,
            approved_at=row.approved_at,
        )

    async def save(self, record: ResultArchiveRecord) -> ResultArchiveRecord:
        """Upsert an approved archive record (auto-computing deterministic embedding if omitted)."""
        emb = record.embedding
        if emb is None and record.event_name:
            emb = compute_deterministic_embedding(
                f"{record.event_name} {record.language} {record.approval_notes or ''}",
                dim=EMBEDDING_DIM,
            )
        prepared = record.model_copy(update={"embedding": emb})
        self._memory_store[prepared.run_id] = prepared

        if self._using_fallback or self._session_factory is None:
            return prepared

        async with self._session_factory() as session:
            stmt = select(ResultArchiveORM).where(ResultArchiveORM.run_id == prepared.run_id)
            existing = (await session.execute(stmt)).scalar_one_or_none()
            if existing is None:
                session.add(
                    ResultArchiveORM(
                        archive_id=prepared.archive_id,
                        run_id=prepared.run_id,
                        brief_hash=prepared.brief_hash,
                        event_name=prepared.event_name,
                        language=prepared.language,
                        artifacts_json=prepared.artifacts_json,
                        approved_by=prepared.approved_by,
                        approval_notes=prepared.approval_notes,
                        total_tokens=prepared.total_tokens,
                        total_cost_usd=prepared.total_cost_usd,
                        embedding=prepared.embedding,
                        approved_at=prepared.approved_at,
                    )
                )
            else:
                existing.brief_hash = prepared.brief_hash
                existing.event_name = prepared.event_name
                existing.language = prepared.language
                existing.artifacts_json = prepared.artifacts_json
                existing.approved_by = prepared.approved_by
                existing.approval_notes = prepared.approval_notes
                existing.total_tokens = prepared.total_tokens
                existing.total_cost_usd = prepared.total_cost_usd
                existing.embedding = prepared.embedding
                existing.approved_at = prepared.approved_at
            await session.commit()
        return prepared

    async def get_by_run_id(self, run_id: str) -> ResultArchiveRecord | None:
        """Fetch an approved archive entry by run_id."""
        if not self._using_fallback and self._session_factory is not None:
            async with self._session_factory() as session:
                stmt = select(ResultArchiveORM).where(ResultArchiveORM.run_id == run_id)
                row = (await session.execute(stmt)).scalar_one_or_none()
                if row is not None:
                    return self._orm_to_record(row)
        return self._memory_store.get(run_id)

    async def list_recent(self, limit: int = 20) -> list[ResultArchiveRecord]:
        """List recently approved archive records."""
        if not self._using_fallback and self._session_factory is not None:
            async with self._session_factory() as session:
                stmt = (
                    select(ResultArchiveORM)
                    .order_by(desc(ResultArchiveORM.approved_at))
                    .limit(limit)
                )
                rows = (await session.execute(stmt)).scalars().all()
                return [self._orm_to_record(r) for r in rows]
        items = sorted(self._memory_store.values(), key=lambda r: r.approved_at, reverse=True)
        return items[:limit]
