"""TemplateRepository backed by PostgreSQL + pgvector with explicit test fallback."""

from __future__ import annotations

import hashlib
import logging
import math
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pgvector.sqlalchemy import Vector
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import JSON, DateTime, String, select, text
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.core.config import get_settings
from app.schemas.common import AgentId, Language

logger = logging.getLogger(__name__)

EMBEDDING_DIM = 64
_TOKEN_RE = re.compile(r"[0-9a-zA-ZÀ-ỹ]+")


def normalize_psycopg_url(database_url: str) -> str:
    """Normalize PostgreSQL URL to use SQLAlchemy's psycopg v3 async dialect."""
    if database_url.startswith("postgresql+psycopg://"):
        return database_url
    if database_url.startswith("postgresql+asyncpg://"):
        return "postgresql+psycopg://" + database_url.removeprefix("postgresql+asyncpg://")
    if database_url.startswith("postgresql://"):
        return "postgresql+psycopg://" + database_url.removeprefix("postgresql://")
    if database_url.startswith("postgres://"):
        return "postgresql+psycopg://" + database_url.removeprefix("postgres://")
    return database_url


def compute_deterministic_embedding(text_input: str, dim: int = EMBEDDING_DIM) -> list[float]:
    """Compute a deterministic unit-normalized hashed bag-of-tokens embedding (0 LLM tokens)."""
    vec = [0.0] * dim
    tokens = _TOKEN_RE.findall(text_input.lower())
    if not tokens:
        return vec

    for token in tokens:
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        bucket = int.from_bytes(digest[:4], "big") % dim
        sign = 1.0 if (digest[4] & 1) == 0 else -1.0
        vec[bucket] += sign

        # Add character trigrams for Vietnamese diacritic / partial-word similarity
        if len(token) >= 3:
            for idx in range(len(token) - 2):
                trigram = token[idx : idx + 3]
                tg_digest = hashlib.sha256(trigram.encode("utf-8")).digest()
                tg_bucket = int.from_bytes(tg_digest[:4], "big") % dim
                tg_sign = 1.0 if (tg_digest[4] & 1) == 0 else -1.0
                vec[tg_bucket] += 0.5 * tg_sign

    norm = math.sqrt(sum(v * v for v in vec))
    if norm == 0.0:
        return vec
    return [v / norm for v in vec]


def _cosine_similarity(left: list[float], right: list[float]) -> float:
    dot = sum(a * b for a, b in zip(left, right, strict=False))
    norm_l = math.sqrt(sum(a * a for a in left))
    norm_r = math.sqrt(sum(b * b for b in right))
    if norm_l == 0.0 or norm_r == 0.0:
        return 0.0
    return dot / (norm_l * norm_r)


class Base(DeclarativeBase):
    """SQLAlchemy declarative base for storage models."""


class TemplateORM(Base):
    """PostgreSQL + pgvector table storing standardized office templates."""

    __tablename__ = "templates"

    template_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    version: Mapped[str] = mapped_column(String(32), nullable=False, default="1.0.0")
    language: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    department_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    file_path: Mapped[str] = mapped_column(String(512), nullable=False)
    schema_fields: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    embedding: Mapped[list[float] | None] = mapped_column(Vector(EMBEDDING_DIM), nullable=True)
    template_origin: Mapped[str] = mapped_column(
        String(64), nullable=False, default="SYNTHETIC_DEV"
    )
    title: Mapped[str] = mapped_column(String(256), nullable=False, default="")
    description: Mapped[str] = mapped_column(String(1024), nullable=False, default="")
    keywords: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC)
    )


class TemplateRecord(BaseModel):
    """Pydantic representation of a registered document/budget/design template."""

    model_config = ConfigDict(extra="forbid")

    template_id: str = Field(..., min_length=1)
    version: str = Field(default="1.0.0", min_length=1)
    language: Language
    department_id: AgentId
    file_path: str = Field(..., min_length=1)
    schema_fields: list[str] = Field(default_factory=list)
    embedding: list[float] | None = None
    template_origin: str = Field(default="SYNTHETIC_DEV", min_length=1)
    title: str = ""
    description: str = ""
    keywords: list[str] = Field(default_factory=list)

    def searchable_text(self) -> str:
        """Concatenate template metadata into a single text string for embedding/keyword search."""
        parts = [
            self.template_id,
            self.title,
            self.description,
            self.department_id.value,
            self.language.value,
            " ".join(self.keywords),
            " ".join(self.schema_fields),
        ]
        return " ".join(p for p in parts if p)


class TemplateRepository:
    """Repository managing templates in PostgreSQL + pgvector with optional in-memory fallback."""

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
        self._fallback_store: dict[str, TemplateRecord] = {}

    @property
    def using_fallback(self) -> bool:
        """True when repository fell back to in-memory store because PostgreSQL was unavailable."""
        return self._using_fallback

    async def initialize(self) -> bool:
        """Initialize PostgreSQL + pgvector schema. Returns True if DB active, else False."""
        try:
            self._engine = create_async_engine(self._database_url, pool_pre_ping=True)
            self._session_factory = async_sessionmaker(self._engine, expire_on_commit=False)
            async with self._engine.begin() as conn:
                await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
                await conn.run_sync(Base.metadata.create_all)
            self._using_fallback = False
            return True
        except Exception as exc:
            await self.close()
            if not self._allow_fallback:
                raise
            logger.warning(
                "PostgreSQL unavailable (%s). Using in-memory fallback TemplateRepository.",
                exc,
            )
            self._using_fallback = True
            return False

    async def close(self) -> None:
        """Dispose database connections cleanly."""
        if self._engine is not None:
            await self._engine.dispose()
            self._engine = None
            self._session_factory = None

    def _ensure_embedding(self, record: TemplateRecord) -> TemplateRecord:
        if record.embedding is None:
            vec = compute_deterministic_embedding(record.searchable_text(), dim=EMBEDDING_DIM)
            return record.model_copy(update={"embedding": vec})
        if len(record.embedding) != EMBEDDING_DIM:
            raise ValueError(
                f"Embedding length must be {EMBEDDING_DIM}, got {len(record.embedding)}."
            )
        return record

    @staticmethod
    def _orm_to_record(row: TemplateORM) -> TemplateRecord:
        emb: list[float] | None = None
        if row.embedding is not None:
            emb = [float(x) for x in row.embedding]
        return TemplateRecord(
            template_id=row.template_id,
            version=row.version,
            language=Language(row.language),
            department_id=AgentId(row.department_id),
            file_path=row.file_path,
            schema_fields=list(row.schema_fields or []),
            embedding=emb,
            template_origin=row.template_origin,
            title=row.title,
            description=row.description,
            keywords=list(row.keywords or []),
        )

    async def upsert(self, record: TemplateRecord) -> TemplateRecord:
        """Insert or update a template record with vector embedding."""
        prepared = self._ensure_embedding(record)
        if self._using_fallback or self._session_factory is None:
            self._fallback_store[prepared.template_id] = prepared
            return prepared

        now = datetime.now(UTC)
        async with self._session_factory() as session:
            existing = await session.get(TemplateORM, prepared.template_id)
            if existing is None:
                session.add(
                    TemplateORM(
                        template_id=prepared.template_id,
                        version=prepared.version,
                        language=prepared.language.value,
                        department_id=prepared.department_id.value,
                        file_path=prepared.file_path,
                        schema_fields=prepared.schema_fields,
                        embedding=prepared.embedding,
                        template_origin=prepared.template_origin,
                        title=prepared.title,
                        description=prepared.description,
                        keywords=prepared.keywords,
                        created_at=now,
                        updated_at=now,
                    )
                )
            else:
                existing.version = prepared.version
                existing.language = prepared.language.value
                existing.department_id = prepared.department_id.value
                existing.file_path = prepared.file_path
                existing.schema_fields = prepared.schema_fields
                existing.embedding = prepared.embedding
                existing.template_origin = prepared.template_origin
                existing.title = prepared.title
                existing.description = prepared.description
                existing.keywords = prepared.keywords
                existing.updated_at = now
            await session.commit()
        return prepared

    async def get(self, template_id: str) -> TemplateRecord | None:
        """Fetch a single template by template_id."""
        if self._using_fallback or self._session_factory is None:
            return self._fallback_store.get(template_id)

        async with self._session_factory() as session:
            row = await session.get(TemplateORM, template_id)
            return self._orm_to_record(row) if row is not None else None

    async def search(
        self,
        *,
        department_id: AgentId | None = None,
        language: Language | None = None,
        query: str | None = None,
        query_embedding: list[float] | None = None,
        top_k: int = 5,
    ) -> list[TemplateRecord]:
        """Search templates by metadata filters, keyword overlap, and vector similarity."""
        if query_embedding is None and query:
            query_embedding = compute_deterministic_embedding(query, dim=EMBEDDING_DIM)

        query_tokens = set(_TOKEN_RE.findall(query.lower())) if query else set()

        if self._using_fallback or self._session_factory is None:
            candidates = list(self._fallback_store.values())
            if department_id is not None:
                candidates = [c for c in candidates if c.department_id == department_id]
            if language is not None:
                candidates = [c for c in candidates if c.language == language]
        else:
            stmt = select(TemplateORM)
            if department_id is not None:
                stmt = stmt.where(TemplateORM.department_id == department_id.value)
            if language is not None:
                stmt = stmt.where(TemplateORM.language == language.value)
            if query_embedding is not None:
                stmt = stmt.order_by(TemplateORM.embedding.cosine_distance(query_embedding))
            stmt = stmt.limit(max(top_k * 3, 20))

            async with self._session_factory() as session:
                result = await session.execute(stmt)
                candidates = [self._orm_to_record(row) for row in result.scalars().all()]

        if not query and query_embedding is None:
            return candidates[:top_k]

        scored: list[tuple[float, TemplateRecord]] = []
        for item in candidates:
            vec_score = (
                _cosine_similarity(item.embedding, query_embedding)
                if item.embedding is not None and query_embedding is not None
                else 0.0
            )
            kw_score = 0.0
            if query_tokens:
                item_tokens = set(_TOKEN_RE.findall(item.searchable_text().lower()))
                overlap = len(query_tokens & item_tokens)
                kw_score = overlap / len(query_tokens)
            combined = 0.65 * vec_score + 0.35 * kw_score
            scored.append((combined, item))

        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [item for _, item in scored[:top_k]]

    async def seed_default_templates(
        self, templates_dir: Path | None = None
    ) -> list[TemplateRecord]:
        """Register the built-in synthetic Phase 2 templates into the repository."""
        base_dir = templates_dir or (Path(__file__).resolve().parent.parent / "templates")
        defaults: list[dict[str, Any]] = [
            {
                "template_id": "tpl_kehoach_vn_v1",
                "version": "1.0.0",
                "language": Language.VI,
                "department_id": AgentId.DOCUMENT,
                "file_path": str(base_dir / "KeHoach_VN.docx"),
                "schema_fields": [
                    "event_name",
                    "organization_unit",
                    "event_date",
                    "event_time",
                    "location",
                    "attendee_count",
                    "total_budget",
                    "objectives",
                    "contents",
                    "schedule",
                ],
                "title": "Kế hoạch tổ chức sự kiện học thuật (VN)",
                "description": (
                    "Biểu mẫu kế hoạch hành chính tiếng Việt có Quốc hiệu, "
                    "Tiêu ngữ và bảng tiến độ."
                ),
                "keywords": ["kế hoạch", "hội thảo", "sự kiện", "nckh", "docx", "tiếng việt"],
            },
            {
                "template_id": "tpl_plan_en_v1",
                "version": "1.0.0",
                "language": Language.EN,
                "department_id": AgentId.DOCUMENT,
                "file_path": str(base_dir / "Plan_EN.docx"),
                "schema_fields": [
                    "event_name",
                    "organization_unit",
                    "event_date",
                    "event_time",
                    "location",
                    "attendee_count",
                    "total_budget",
                    "objectives",
                    "contents",
                    "schedule",
                ],
                "title": "Academic Event & Research Implementation Plan (EN)",
                "description": (
                    "English implementation plan template for cross-lingual academic events."
                ),
                "keywords": ["plan", "conference", "research", "workshop", "docx", "english"],
            },
            {
                "template_id": "tpl_dutoan_vn_v1",
                "version": "1.0.0",
                "language": Language.VI,
                "department_id": AgentId.FINANCE,
                "file_path": str(base_dir / "DuToan_VN.xlsx"),
                "schema_fields": [
                    "event_name",
                    "event_date",
                    "location",
                    "budget_vnd",
                    "line_items",
                ],
                "title": "Bảng dự toán kinh phí sự kiện (VN)",
                "description": (
                    "Biểu mẫu Excel dự toán có công thức thật =D*E và =SUM "
                    "đối chiếu định mức chi."
                ),
                "keywords": ["dự toán", "kinh phí", "tài chính", "định mức", "xlsx", "excel"],
            },
            {
                "template_id": "tpl_budget_en_v1",
                "version": "1.0.0",
                "language": Language.EN,
                "department_id": AgentId.FINANCE,
                "file_path": str(base_dir / "Budget_EN.xlsx"),
                "schema_fields": [
                    "event_name",
                    "event_date",
                    "location",
                    "budget_vnd",
                    "line_items",
                ],
                "title": "Event & Research Budget Estimate (EN)",
                "description": (
                    "English Excel budget template with real formulas and spending norm audit."
                ),
                "keywords": ["budget", "finance", "estimate", "cost", "xlsx", "english"],
            },
            {
                "template_id": "tpl_poster_vn_v1",
                "version": "1.0.0",
                "language": Language.VI,
                "department_id": AgentId.DESIGN,
                "file_path": str(base_dir / "Poster_VN.html"),
                "schema_fields": [
                    "event_name",
                    "organization_unit",
                    "event_date",
                    "event_time",
                    "location",
                    "brand_primary",
                    "brand_accent",
                    "background_image_url",
                ],
                "title": "Poster sự kiện học thuật hiện đại (VN)",
                "description": (
                    "Template HTML/CSS render bằng Playwright với lớp chữ tách khỏi ảnh nền."
                ),
                "keywords": ["poster", "thiết kế", "truyền thông", "html", "png", "pdf"],
            },
        ]

        stored: list[TemplateRecord] = []
        for item in defaults:
            rec = TemplateRecord(template_origin="SYNTHETIC_DEV", **item)
            stored.append(await self.upsert(rec))
        return stored
