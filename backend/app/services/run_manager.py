"""RunManager: manages LangGraph run lifecycle, Postgres checkpoints, result_archive, and SSE."""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from collections.abc import AsyncIterator, Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import MemorySaver
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.types import Command
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool
from sqlalchemy import DateTime, Float, String, desc, select
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.core.config import Settings, get_settings
from app.core.llm_client import LiteLLMClient, RunBudgetTracker
from app.departments import DepartmentRegistry, create_default_registry, make_telemetry_event
from app.graph.checkpoint_serializer import build_checkpoint_serializer
from app.graph.workflow import (
    WorkflowDependencies,
    WorkflowGraphState,
    _append_events_jsonl,
    build_research_office_graph,
)
from app.schemas.api import RunDetailResponse, RunSummary
from app.schemas.artifact import DepartmentArtifact
from app.schemas.common import Language, RoomId, RoomStatus, WorkflowStatus
from app.schemas.escalation import HumanResolution
from app.schemas.state import ExperimentConfig
from app.schemas.telemetry import TelemetryEvent
from app.services.run_recovery import (
    load_run_detail_snapshot,
    recover_run_detail_from_disk,
    save_run_detail_snapshot,
)
from app.storage.artifact_storage import ArtifactStorage
from app.storage.result_archive import ResultArchiveRecord, ResultArchiveRepository
from app.storage.template_store import TemplateRepository, normalize_psycopg_url

logger = logging.getLogger(__name__)

_PAUSED_OR_TERMINAL_STATUSES = {
    WorkflowStatus.COMPLETED,
    WorkflowStatus.FAILED,
    WorkflowStatus.NEEDS_HUMAN_DECISION,
    WorkflowStatus.AWAITING_FINAL_APPROVAL,
}


def _to_plain_psycopg_conninfo(database_url: str) -> str:
    """Convert SQLAlchemy postgres URL to standard libpq/psycopg conninfo string."""
    for prefix in ("postgresql+psycopg://", "postgresql+asyncpg://"):
        if database_url.startswith(prefix):
            return "postgresql://" + database_url.removeprefix(prefix)
    return database_url


class RunBase(DeclarativeBase):
    """SQLAlchemy base for run metadata and approved result archive."""


class WorkflowRunORM(RunBase):
    """Persistent run metadata table in PostgreSQL."""

    __tablename__ = "workflow_runs"

    run_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    user_request: Mapped[str] = mapped_column(String(4096), nullable=False, default="")
    brief_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    total_cost_usd: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC)
    )


def compute_room_statuses(events: list[TelemetryEvent]) -> dict[str, RoomStatus]:
    """Build live status map for all 13 RoomIds from chronological TelemetryEvents."""
    statuses: dict[str, RoomStatus] = {room.value: RoomStatus.IDLE for room in RoomId}
    for ev in events:
        if ev.event_type != "workflow_status_changed":
            statuses[ev.room_id.value] = ev.status
    return statuses


class RunManager:
    """Coordinates LangGraph runs, Postgres checkpoints, result archive, and live SSE."""

    def __init__(
        self,
        *,
        settings: Settings | None = None,
        llm_client: LiteLLMClient | None = None,
        registry: DepartmentRegistry | None = None,
        artifact_storage: ArtifactStorage | None = None,
        template_repo: TemplateRepository | None = None,
        result_archive: ResultArchiveRepository | None = None,
        checkpointer: BaseCheckpointSaver | None = None,
        use_postgres_checkpointer: bool = False,
        allow_db_fallback: bool = True,
        norms_path: Path | None = None,
        on_event: Callable[[TelemetryEvent], None] | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self._live_room_statuses: dict[str, dict[str, RoomStatus]] = {}
        self._last_errors: dict[str, str] = {}
        self._on_event = on_event
        self.llm_client = llm_client or LiteLLMClient(
            self.settings,
            on_error=self._record_llm_error,
        )
        if llm_client is not None and llm_client._on_error is None:
            llm_client._on_error = self._record_llm_error
        self.registry = registry or create_default_registry()
        self.artifact_storage = artifact_storage or ArtifactStorage()
        self.template_repo = template_repo or TemplateRepository(
            database_url=self.settings.database_url,
            allow_fallback=allow_db_fallback,
        )
        self.result_archive = result_archive or ResultArchiveRepository(
            database_url=self.settings.database_url,
            allow_fallback=allow_db_fallback,
        )
        self._injected_checkpointer = checkpointer
        self._use_postgres_checkpointer = use_postgres_checkpointer
        self._allow_db_fallback = allow_db_fallback
        self._norms_path = norms_path

        self._pg_pool: AsyncConnectionPool | None = None
        self._checkpointer: BaseCheckpointSaver | None = None
        self._graph: Any | None = None
        self._engine: AsyncEngine | None = None
        self._session_factory: async_sessionmaker | None = None
        self._using_db_fallback = True

        self._memory_runs: dict[str, RunSummary] = {}
        self._active_tasks: dict[str, asyncio.Task[Any]] = {}
        self._trackers: dict[str, RunBudgetTracker] = {}
        self._subscribers: dict[str, list[asyncio.Queue[TelemetryEvent | None]]] = {}

    @property
    def using_postgres_checkpointer(self) -> bool:
        """True when backed by real AsyncPostgresSaver."""
        return isinstance(self._checkpointer, AsyncPostgresSaver)

    async def startup(self) -> None:
        """Initialize DB pools, checkpointer tables, repositories, and compiled graph."""
        await self.template_repo.initialize()
        await self.template_repo.seed_default_templates()
        await self.result_archive.initialize()

        # 1. Initialize run metadata & result_archive tables in PostgreSQL (optional fallback)
        try:
            sa_url = normalize_psycopg_url(self.settings.database_url)
            self._engine = create_async_engine(sa_url, pool_pre_ping=True)
            self._session_factory = async_sessionmaker(self._engine, expire_on_commit=False)
            async with self._engine.begin() as conn:
                await conn.run_sync(RunBase.metadata.create_all)
            self._using_db_fallback = False
        except Exception as exc:
            if self._engine is not None:
                await self._engine.dispose()
                self._engine = None
                self._session_factory = None
            if not self._allow_db_fallback:
                raise
            logger.warning("Run metadata DB unavailable (%s); using in-memory store.", exc)
            self._using_db_fallback = True

        # 2. Configure LangGraph checkpointer (injected > AsyncPostgresSaver > MemorySaver)
        serde = build_checkpoint_serializer()
        if self._injected_checkpointer is not None:
            self._checkpointer = self._injected_checkpointer
        elif self._use_postgres_checkpointer:
            try:
                conninfo = _to_plain_psycopg_conninfo(self.settings.database_url)
                self._pg_pool = AsyncConnectionPool(
                    conninfo=conninfo,
                    max_size=10,
                    open=False,
                    kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row},
                )
                await self._pg_pool.open()
                pg_saver = AsyncPostgresSaver(self._pg_pool, serde=serde)
                await pg_saver.setup()
                self._checkpointer = pg_saver
            except Exception as exc:
                if self._pg_pool is not None:
                    await self._pg_pool.close()
                    self._pg_pool = None
                if not self._allow_db_fallback:
                    raise
                logger.warning(
                    "Postgres checkpointer unavailable (%s); using MemorySaver fallback.", exc
                )
                self._checkpointer = MemorySaver(serde=serde)
        else:
            self._checkpointer = MemorySaver(serde=serde)

        deps = WorkflowDependencies(
            llm_client=self.llm_client,
            registry=self.registry,
            artifact_storage=self.artifact_storage,
            template_repo=self.template_repo,
            norms_path=self._norms_path,
            on_events=self._broadcast_events,
        )
        self._graph = build_research_office_graph(deps, checkpointer=self._checkpointer)

    async def shutdown(self) -> None:
        """Cancel pending background tasks cleanly and close DB/checkpointer pools."""
        for task in list(self._active_tasks.values()):
            if not task.done():
                task.cancel()
        if self._active_tasks:
            await asyncio.gather(*self._active_tasks.values(), return_exceptions=True)
        self._active_tasks.clear()

        if self._pg_pool is not None:
            await self._pg_pool.close()
            self._pg_pool = None
        if self._engine is not None:
            await self._engine.dispose()
            self._engine = None
            self._session_factory = None
        await self.result_archive.close()
        await self.template_repo.close()

    def _record_llm_error(self, info: dict[str, Any]) -> None:
        run_id = str(info.get("run_id", ""))
        if not run_id:
            return
        msg = (
            f"[{info.get('role')}/{info.get('model')} attempt "
            f"{info.get('attempt')}/{info.get('max_attempts')}] "
            f"{info.get('error_type')}: {info.get('error')}"
        )
        self._last_errors[run_id] = msg
        err_ev = make_telemetry_event(
            run_id=run_id,
            event_type="llm_call",
            room_id=RoomId.ORCHESTRATOR,
            status=RoomStatus.RUNNING,
            message=f"Lỗi gọi LLM: {msg}",
            model_name=str(info.get("model", "")) or None,
            error=msg,
        )
        _append_events_jsonl(self.artifact_storage, run_id, [err_ev])
        if self._on_event is not None:
            self._on_event(err_ev)

    def get_last_error(self, run_id: str) -> str | None:
        """Return the most recent recorded LLM/runtime error for run_id, if any."""
        return self._last_errors.get(run_id)

    def _broadcast_events(self, events: list[TelemetryEvent]) -> None:
        for ev in events:
            room_map = self._live_room_statuses.setdefault(
                ev.run_id,
                {room.value: RoomStatus.IDLE for room in RoomId},
            )
            room_map[ev.room_id.value] = ev.status
            if ev.error:
                self._last_errors[ev.run_id] = ev.error
            if self._on_event is not None:
                self._on_event(ev)
            for queue in list(self._subscribers.get(ev.run_id, [])):
                queue.put_nowait(ev)

    def _notify_stream_pause(self, run_id: str) -> None:
        for queue in list(self._subscribers.get(run_id, [])):
            queue.put_nowait(None)

    async def _upsert_run_summary(self, summary: RunSummary) -> None:
        self._memory_runs[summary.run_id] = summary
        if self._using_db_fallback or self._session_factory is None:
            return
        async with self._session_factory() as session:
            existing = await session.get(WorkflowRunORM, summary.run_id)
            if existing is None:
                session.add(
                    WorkflowRunORM(
                        run_id=summary.run_id,
                        status=summary.status.value,
                        user_request=summary.user_request,
                        brief_hash=summary.brief_hash,
                        total_cost_usd=summary.total_cost_usd,
                        created_at=summary.created_at,
                        updated_at=summary.updated_at,
                    )
                )
            else:
                existing.status = summary.status.value
                existing.brief_hash = summary.brief_hash
                existing.total_cost_usd = summary.total_cost_usd
                existing.updated_at = summary.updated_at
            await session.commit()

    async def _get_run_summary(self, run_id: str) -> RunSummary | None:
        if not self._using_db_fallback and self._session_factory is not None:
            async with self._session_factory() as session:
                row = await session.get(WorkflowRunORM, run_id)
                if row is not None:
                    return RunSummary(
                        run_id=row.run_id,
                        status=WorkflowStatus(row.status),
                        user_request=row.user_request,
                        brief_hash=row.brief_hash,
                        total_cost_usd=row.total_cost_usd,
                        created_at=row.created_at,
                        updated_at=row.updated_at,
                    )
        return self._memory_runs.get(run_id)

    async def get_archived_result(self, run_id: str) -> ResultArchiveRecord | None:
        """Retrieve an approved ResultArchiveRecord by run_id (used in Phase 4/6 & tests)."""
        return await self.result_archive.get_by_run_id(run_id)

    async def start_run(
        self,
        *,
        user_request: str,
        language: Language = Language.VI,
        attachments: list[str] | None = None,
        experiment_config: ExperimentConfig | None = None,
        run_id: str | None = None,
    ) -> RunSummary:
        """Create a new run_id and launch the LangGraph workflow as a background asyncio.Task."""
        if self._graph is None:
            raise RuntimeError("RunManager.startup() must be called before start_run().")

        rid = run_id or f"run_{uuid.uuid4().hex[:12]}"
        exp_cfg = experiment_config or ExperimentConfig(
            max_retries=self.settings.max_retries,
            max_cost_usd=self.settings.max_cost_usd_per_run,
            temperature=self.settings.llm_temperature,
            seed=self.settings.llm_seed,
            mode=self.settings.experiment_mode,
        )
        now = datetime.now(UTC)
        summary = RunSummary(
            run_id=rid,
            status=WorkflowStatus.PENDING,
            user_request=user_request,
            created_at=now,
            updated_at=now,
        )
        await self._upsert_run_summary(summary)

        prompt_with_meta = user_request
        if attachments:
            prompt_with_meta += f"\nAttachments: {json.dumps(attachments, ensure_ascii=False)}"
        if language != Language.VI:
            prompt_with_meta += f"\nPreferred language: {language.value}"

        initial_state = WorkflowGraphState(
            run_id=rid,
            user_request=prompt_with_meta,
            experiment_config=exp_cfg,
        )

        task = asyncio.create_task(self._run_background(rid, initial_state))
        self._active_tasks[rid] = task
        return summary

    async def _run_background(self, run_id: str, initial_state: WorkflowGraphState) -> None:
        config = {"configurable": {"thread_id": run_id}}
        try:
            await self._graph.ainvoke(initial_state, config=config)
            await self._sync_summary_from_checkpoint(run_id)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.exception("Unhandled error in background run '%s': %s", run_id, exc)
            err_ev = make_telemetry_event(
                run_id=run_id,
                event_type="workflow_status_changed",
                room_id=RoomId.ORCHESTRATOR,
                status=RoomStatus.FAILED,
                message=f"Lỗi runtime ngoài dự kiến: {exc}",
                error=f"{type(exc).__name__}: {exc}",
            )
            _append_events_jsonl(
                self.artifact_storage,
                run_id,
                [err_ev],
                on_events=self._broadcast_events,
            )
            existing = await self._get_run_summary(run_id)
            now = datetime.now(UTC)
            failed_summary = RunSummary(
                run_id=run_id,
                status=WorkflowStatus.FAILED,
                user_request=existing.user_request if existing else "",
                brief_hash=existing.brief_hash if existing else None,
                total_cost_usd=existing.total_cost_usd if existing else 0.0,
                created_at=existing.created_at if existing else now,
                updated_at=now,
            )
            await self._upsert_run_summary(failed_summary)
        finally:
            self._notify_stream_pause(run_id)

    async def wait_for_run(self, run_id: str, timeout: float = 60.0) -> RunDetailResponse:
        """Await active background task for run_id (useful in tests and CLI scripts)."""
        task = self._active_tasks.get(run_id)
        if task is not None and not task.done():
            await asyncio.wait_for(asyncio.shield(task), timeout=timeout)
        return await self.get_run_detail(run_id)

    async def cancel_run(self, run_id: str, *, reason: str = "Cancelled by caller") -> None:
        """Cancel an active background run cleanly and mark it FAILED to avoid orphan RUNNING."""
        task = self._active_tasks.pop(run_id, None)
        if task is not None and not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

        existing = await self._get_run_summary(run_id)
        now = datetime.now(UTC)
        failed_summary = RunSummary(
            run_id=run_id,
            status=WorkflowStatus.FAILED,
            user_request=existing.user_request if existing else "",
            brief_hash=existing.brief_hash if existing else None,
            total_cost_usd=existing.total_cost_usd if existing else 0.0,
            created_at=existing.created_at if existing else now,
            updated_at=now,
        )
        await self._upsert_run_summary(failed_summary)
        cancel_ev = make_telemetry_event(
            run_id=run_id,
            event_type="workflow_status_changed",
            room_id=RoomId.ORCHESTRATOR,
            status=RoomStatus.FAILED,
            message=reason,
            error="CancelledOrTimedOut",
        )
        _append_events_jsonl(
            self.artifact_storage,
            run_id,
            [cancel_ev],
            on_events=self._broadcast_events,
        )
        self._notify_stream_pause(run_id)

    async def _sync_summary_from_checkpoint(self, run_id: str) -> RunSummary | None:
        snap = await self._graph.aget_state({"configurable": {"thread_id": run_id}})
        if not snap or not snap.values:
            return await self._get_run_summary(run_id)
        state = WorkflowGraphState.model_validate(snap.values)
        existing = await self._get_run_summary(run_id)
        now = datetime.now(UTC)
        summary = RunSummary(
            run_id=run_id,
            status=state.workflow_status,
            user_request=existing.user_request if existing else state.user_request,
            brief_hash=state.event_brief.brief_hash if state.event_brief else None,
            total_cost_usd=state.total_cost_usd,
            created_at=existing.created_at if existing else now,
            updated_at=now,
        )
        await self._upsert_run_summary(summary)
        try:
            detail = self._build_detail_from_state(run_id, state, summary)
            save_run_detail_snapshot(self.artifact_storage.base_dir, detail)
        except Exception as exc:
            logger.debug("Could not write run_detail snapshot for '%s': %s", run_id, exc)
        return summary

    async def list_runs(self, limit: int = 50) -> list[RunSummary]:
        """List recent runs ordered by created_at descending."""
        if not self._using_db_fallback and self._session_factory is not None:
            async with self._session_factory() as session:
                stmt = (
                    select(WorkflowRunORM)
                    .order_by(desc(WorkflowRunORM.created_at))
                    .limit(limit)
                )
                rows = (await session.execute(stmt)).scalars().all()
                return [
                    RunSummary(
                        run_id=r.run_id,
                        status=WorkflowStatus(r.status),
                        user_request=r.user_request,
                        brief_hash=r.brief_hash,
                        total_cost_usd=r.total_cost_usd,
                        created_at=r.created_at,
                        updated_at=r.updated_at,
                    )
                    for r in rows
                ]
        runs = sorted(self._memory_runs.values(), key=lambda r: r.created_at, reverse=True)
        return runs[:limit]

    def _build_detail_from_state(
        self,
        run_id: str,
        state: WorkflowGraphState,
        summary: RunSummary | None,
    ) -> RunDetailResponse:
        room_statuses = compute_room_statuses(state.telemetry_events)
        live_rooms = self._live_room_statuses.get(run_id)
        if live_rooms:
            for r_key, r_val in live_rooms.items():
                if r_val != RoomStatus.IDLE:
                    room_statuses[r_key] = r_val
        all_artifacts: list[DepartmentArtifact] = [
            art for items in state.artifacts.values() for art in items
        ]
        active_artifacts = [a for a in all_artifacts if a.is_latest]
        artifact_history = [a for a in all_artifacts if not a.is_latest]
        total_in = sum(ev.input_tokens for ev in state.telemetry_events)
        total_out = sum(ev.output_tokens for ev in state.telemetry_events)

        return RunDetailResponse(
            run_id=run_id,
            status=state.workflow_status,
            room_statuses=room_statuses,
            event_brief=state.event_brief,
            routing_plan=state.routing_plan,
            artifacts=all_artifacts,
            active_artifacts=active_artifacts,
            artifact_history=artifact_history,
            review_reports=state.review_reports,
            escalation_request=state.pending_escalation,
            total_input_tokens=total_in,
            total_output_tokens=total_out,
            total_tokens=total_in + total_out,
            total_cost_usd=state.total_cost_usd,
            created_at=summary.created_at if summary else None,
            updated_at=summary.updated_at if summary else None,
        )

    async def get_run_detail(self, run_id: str) -> RunDetailResponse:
        """Load full state, 13-room status map, artifacts, reviews, and token/cost totals."""
        if self._graph is None:
            raise RuntimeError("RunManager.startup() must be called first.")

        summary = await self._get_run_summary(run_id)
        snap = await self._graph.aget_state({"configurable": {"thread_id": run_id}})
        if (not snap or not snap.values) and summary is None:
            raise KeyError(f"Run '{run_id}' not found.")

        if not snap or not snap.values:
            assert summary is not None
            live_rooms = self._live_room_statuses.get(run_id)
            cached_detail = load_run_detail_snapshot(self.artifact_storage.base_dir, run_id)
            if cached_detail is not None:
                return cached_detail.model_copy(
                    update={
                        "status": summary.status,
                        "updated_at": summary.updated_at,
                    }
                )
            return recover_run_detail_from_disk(
                self.artifact_storage.base_dir,
                summary,
                live_rooms=live_rooms,
                norms_path=self._norms_path,
            )

        state = WorkflowGraphState.model_validate(snap.values)
        return self._build_detail_from_state(run_id, state, summary)

    async def resolve_escalation(
        self, run_id: str, resolution: HumanResolution
    ) -> RunDetailResponse:
        """Resume a paused human_escalation_gate with HumanResolution via Command(resume=...)."""
        config = {"configurable": {"thread_id": run_id}}
        snap = await self._graph.aget_state(config)
        if not snap or not snap.values:
            raise KeyError(f"Run '{run_id}' not found.")
        if "human_escalation_gate" not in snap.next:
            raise ValueError(
                f"Run '{run_id}' is not paused at human_escalation_gate (next={snap.next})."
            )

        await self._graph.ainvoke(Command(resume=resolution), config=config)
        await self._sync_summary_from_checkpoint(run_id)
        self._notify_stream_pause(run_id)
        return await self.get_run_detail(run_id)

    async def approve_run(
        self,
        run_id: str,
        *,
        approved: bool = True,
        decided_by: str = "human",
        notes: str | None = None,
    ) -> RunDetailResponse:
        """Resume human_approval_gate, mark artifacts approved=True, and persist result_archive."""
        config = {"configurable": {"thread_id": run_id}}
        snap = await self._graph.aget_state(config)
        if not snap or not snap.values:
            raise KeyError(f"Run '{run_id}' not found.")
        if "human_approval_gate" not in snap.next:
            raise ValueError(
                f"Run '{run_id}' is not paused at human_approval_gate (next={snap.next})."
            )

        await self._graph.ainvoke(
            Command(resume={"approved": approved, "decided_by": decided_by, "notes": notes}),
            config=config,
        )
        await self._sync_summary_from_checkpoint(run_id)
        detail = await self.get_run_detail(run_id)

        if approved and detail.status == WorkflowStatus.COMPLETED:
            approved_arts = [
                a.model_dump(mode="json") for a in detail.active_artifacts if a.approved
            ]
            archive_rec = ResultArchiveRecord(
                archive_id=f"arc_{uuid.uuid4().hex[:10]}",
                run_id=run_id,
                brief_hash=detail.event_brief.brief_hash if detail.event_brief else None,
                event_name=detail.event_brief.title if detail.event_brief else "",
                language=detail.event_brief.language.value if detail.event_brief else "vi",
                artifacts_json=approved_arts,
                approved_by=decided_by,
                approval_notes=notes,
                total_tokens=detail.total_tokens,
                total_cost_usd=detail.total_cost_usd,
                approved_at=datetime.now(UTC),
            )
            await self.result_archive.save(archive_rec)

        self._notify_stream_pause(run_id)
        return detail

    async def get_artifact_download_info(
        self, run_id: str, artifact_id: str
    ) -> tuple[Path, str, str]:
        """Resolve an artifact file path with strict path-traversal containment validation."""
        detail = await self.get_run_detail(run_id)
        target: DepartmentArtifact | None = next(
            (a for a in detail.artifacts if a.artifact_id == artifact_id),
            None,
        )
        if target is None:
            raise KeyError(f"Artifact '{artifact_id}' not found in run '{run_id}'.")

        run_root = (self.artifact_storage.base_dir / "runs" / run_id).resolve()
        resolved = Path(target.file_path).resolve()
        try:
            resolved.relative_to(run_root)
        except ValueError as exc:
            raise PermissionError(
                f"Artifact path '{resolved}' escapes run storage root '{run_root}'."
            ) from exc

        if not resolved.is_file():
            raise FileNotFoundError(f"Artifact file missing on disk: {resolved}")

        return resolved, target.filename, target.mime_type

    async def stream_events(
        self,
        run_id: str,
        *,
        from_index: int = 0,
        last_event_id: str | None = None,
        heartbeat_seconds: float = 15.0,
    ) -> AsyncIterator[str]:
        """Yield SSE frames replaying events.jsonl (with from_index/Last-Event-ID), then live."""
        detail = await self.get_run_detail(run_id)

        queue: asyncio.Queue[TelemetryEvent | None] = asyncio.Queue()
        self._subscribers.setdefault(run_id, []).append(queue)
        seen_ids: set[str] = set()

        try:
            # 1. Replay persisted events.jsonl from start (respecting from_index / Last-Event-ID)
            jsonl_path = self.artifact_storage.base_dir / "runs" / run_id / "events.jsonl"
            persisted: list[TelemetryEvent] = []
            if jsonl_path.is_file():
                for line in jsonl_path.read_text(encoding="utf-8").splitlines():
                    stripped = line.strip()
                    if stripped:
                        persisted.append(TelemetryEvent.model_validate_json(stripped))

            start_idx = max(0, from_index)
            if last_event_id:
                for idx, ev in enumerate(persisted):
                    if ev.event_id == last_event_id:
                        start_idx = max(start_idx, idx + 1)
                        break

            for ev in persisted[:start_idx]:
                seen_ids.add(ev.event_id)

            for ev in persisted[start_idx:]:
                if ev.event_id not in seen_ids:
                    seen_ids.add(ev.event_id)
                    payload = json.dumps(ev.to_sse_payload(), ensure_ascii=False)
                    yield f"id: {ev.event_id}\ndata: {payload}\n\n"

            # Refresh status; if already paused/terminal and no active task, end stream cleanly
            detail = await self.get_run_detail(run_id)
            task = self._active_tasks.get(run_id)
            if detail.status in _PAUSED_OR_TERMINAL_STATUSES and (task is None or task.done()):
                return

            # 2. Stream live events until paused/terminal with periodic keep-alive heartbeat
            while True:
                try:
                    item = await asyncio.wait_for(queue.get(), timeout=heartbeat_seconds)
                except TimeoutError:
                    yield ": keep-alive\n\n"
                    cur = await self.get_run_detail(run_id)
                    cur_task = self._active_tasks.get(run_id)
                    if cur.status in _PAUSED_OR_TERMINAL_STATUSES and (
                        cur_task is None or cur_task.done()
                    ):
                        break
                    continue

                if item is None:
                    while not queue.empty():
                        rem = queue.get_nowait()
                        if rem is not None and rem.event_id not in seen_ids:
                            seen_ids.add(rem.event_id)
                            payload = json.dumps(rem.to_sse_payload(), ensure_ascii=False)
                            yield f"id: {rem.event_id}\ndata: {payload}\n\n"
                    break

                if item.event_id not in seen_ids:
                    seen_ids.add(item.event_id)
                    payload = json.dumps(item.to_sse_payload(), ensure_ascii=False)
                    yield f"id: {item.event_id}\ndata: {payload}\n\n"
        finally:
            subs = self._subscribers.get(run_id, [])
            if queue in subs:
                subs.remove(queue)
