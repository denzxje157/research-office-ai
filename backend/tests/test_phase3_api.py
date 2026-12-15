"""Real Phase 3B FastAPI HTTP/SSE integration tests & PostgreSQL AsyncPostgresSaver restart test."""

from __future__ import annotations

import asyncio
import json
import socket
import sys
from pathlib import Path
from typing import Any

import httpx
import litellm
import pytest
from langgraph.checkpoint.memory import MemorySaver
from pydantic import BaseModel

from app.core.config import Settings
from app.core.llm_client import LiteLLMClient
from app.departments import create_default_registry
from app.graph.checkpoint_serializer import build_checkpoint_serializer
from app.main import create_app
from app.schemas.common import ModelRole, RoomId, RoomStatus, WorkflowStatus
from app.schemas.telemetry import TelemetryEvent
from app.services.run_manager import RunManager
from app.storage.artifact_storage import ArtifactStorage
from app.storage.template_store import TemplateRepository
from tests.test_phase3_workflow import (
    _compliant_finance_payload,
    _ScriptedLLM,
    _violating_finance_payload,
)


def _is_postgres_port_open(host: str = "127.0.0.1", port: int = 5432) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.5)
        return sock.connect_ex((host, port)) == 0


async def _make_test_manager(
    tmp_path: Path,
    scripted: _ScriptedLLM,
    *,
    cost_per_call: float = 0.002,
) -> RunManager:
    settings = Settings(
        database_url="postgresql+psycopg://invalid:invalid@127.0.0.1:59999/none",
        cors_origins="http://localhost:3000",
    )
    llm_client = LiteLLMClient(
        settings,
        acompletion_fn=scripted,
        cost_calculator_fn=lambda _resp: cost_per_call,
    )
    storage = ArtifactStorage(base_dir=tmp_path / "storage")
    repo = TemplateRepository(database_url=settings.database_url, allow_fallback=True)
    manager = RunManager(
        settings=settings,
        llm_client=llm_client,
        registry=create_default_registry(),
        artifact_storage=storage,
        template_repo=repo,
        checkpointer=MemorySaver(serde=build_checkpoint_serializer()),
        use_postgres_checkpointer=False,
        allow_db_fallback=True,
    )
    await manager.startup()
    return manager


@pytest.mark.asyncio
async def test_api_1_full_run_download_and_approve(tmp_path: Path) -> None:
    """Scenario 1: POST /api/runs -> AWAITING_FINAL_APPROVAL -> download real files -> approve."""
    scripted = _ScriptedLLM(
        selected_agents=["document", "finance", "design"],
        finance_sequence=[_compliant_finance_payload()],
    )
    manager = await _make_test_manager(tmp_path, scripted)
    app = create_app(run_manager=manager)

    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.post(
                "/api/runs",
                json={
                    "user_request": "Lập kế hoạch, dự toán 25 triệu và poster Hội thảo AI 2026.",
                    "language": "vi",
                },
            )
            assert resp.status_code == 202
            run_id = resp.json()["run_id"]

            await manager.wait_for_run(run_id)

            # Check GET /api/runs list
            list_resp = await client.get("/api/runs")
            assert list_resp.status_code == 200
            assert any(r["run_id"] == run_id for r in list_resp.json())

            # Check GET /api/runs/{run_id}
            detail_resp = await client.get(f"/api/runs/{run_id}")
            assert detail_resp.status_code == 200
            detail = detail_resp.json()
            assert detail["status"] == WorkflowStatus.AWAITING_FINAL_APPROVAL.value
            assert len(detail["room_statuses"]) == len(RoomId)
            assert detail["total_tokens"] > 0
            assert detail["total_cost_usd"] > 0

            artifacts = detail["artifacts"]
            assert len(artifacts) >= 3
            assert all(a["approved"] is False for a in artifacts)

            # Download real .docx, .xlsx, .png files via HTTP
            downloaded_types: set[str] = set()
            for art in artifacts:
                dl = await client.get(f"/api/runs/{run_id}/artifacts/{art['artifact_id']}/download")
                assert dl.status_code == 200
                assert len(dl.content) > 1_000
                if art["artifact_type"] == "png":
                    assert dl.content[:8] == b"\x89PNG\r\n\x1a\n"
                elif art["artifact_type"] in {"docx", "xlsx"}:
                    assert dl.content[:2] == b"PK"
                downloaded_types.add(art["artifact_type"])
            assert {"docx", "xlsx", "png"}.issubset(downloaded_types)

            # Approve via POST /api/runs/{run_id}/approve
            app_resp = await client.post(
                f"/api/runs/{run_id}/approve",
                json={"approved": True, "decided_by": "ts_nguyen_a", "notes": "Đạt yêu cầu."},
            )
            assert app_resp.status_code == 200
            approved_detail = app_resp.json()
            assert approved_detail["status"] == WorkflowStatus.COMPLETED.value
            assert all(a["approved"] is True for a in approved_detail["artifacts"])
            assert approved_detail["room_statuses"][RoomId.RESULT_ARCHIVE.value] == (
                RoomStatus.COMPLETED.value
            )

            archived = await manager.get_archived_result(run_id)
            assert archived is not None
            assert archived.approved_by == "ts_nguyen_a"
    finally:
        await manager.shutdown()


@pytest.mark.asyncio
async def test_api_2_sse_stream_and_replay(tmp_path: Path) -> None:
    """Scenario 2: GET /api/runs/{run_id}/events replays valid SSE frames matching events.jsonl."""
    scripted = _ScriptedLLM(selected_agents=["design"])
    manager = await _make_test_manager(tmp_path, scripted)
    app = create_app(run_manager=manager)

    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            create = await client.post(
                "/api/runs",
                json={"user_request": "Chỉ làm poster cho Hội thảo AI 2026."},
            )
            assert create.status_code == 202
            run_id = create.json()["run_id"]
            await manager.wait_for_run(run_id)

            sse_resp = await client.get(f"/api/runs/{run_id}/events")
            assert sse_resp.status_code == 200
            assert sse_resp.headers["content-type"].startswith("text/event-stream")

            frames = [
                line.removeprefix("data: ").strip()
                for line in sse_resp.text.splitlines()
                if line.startswith("data: ")
            ]
            assert len(frames) >= 5
            parsed_sse = [TelemetryEvent.model_validate(json.loads(f)) for f in frames]

            jsonl_path = manager.artifact_storage.base_dir / "runs" / run_id / "events.jsonl"
            jsonl_events = [
                TelemetryEvent.model_validate_json(ln)
                for ln in jsonl_path.read_text(encoding="utf-8").splitlines()
                if ln.strip()
            ]
            assert [e.event_id for e in parsed_sse] == [e.event_id for e in jsonl_events]
            rooms_seen = {e.room_id for e in parsed_sse}
            assert {RoomId.ORCHESTRATOR, RoomId.DESIGN, RoomId.REVIEWER}.issubset(rooms_seen)

            # Verify Last-Event-ID / from_index replay resumes without duplicating earlier events
            pivot_id = parsed_sse[2].event_id
            resumed_sse = await client.get(
                f"/api/runs/{run_id}/events",
                headers={"Last-Event-ID": pivot_id},
            )
            assert resumed_sse.status_code == 200
            resumed_frames = [
                line.removeprefix("data: ").strip()
                for line in resumed_sse.text.splitlines()
                if line.startswith("data: ")
            ]
            assert len(resumed_frames) == len(frames) - 3
    finally:
        await manager.shutdown()


@pytest.mark.asyncio
async def test_api_3_escalation_and_http_resolve(tmp_path: Path) -> None:
    """Scenario 3: Non-converging finance loop -> NEEDS_HUMAN_DECISION -> POST /resolve -> OK."""
    scripted = _ScriptedLLM(
        selected_agents=["finance"],
        finance_sequence=[_violating_finance_payload(), _violating_finance_payload()],
    )
    manager = await _make_test_manager(tmp_path, scripted)
    app = create_app(run_manager=manager)

    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            create = await client.post(
                "/api/runs",
                json={"user_request": "Lập dự toán kinh phí hội thảo 25 triệu."},
            )
            run_id = create.json()["run_id"]
            await manager.wait_for_run(run_id)

            detail = (await client.get(f"/api/runs/{run_id}")).json()
            assert detail["status"] == WorkflowStatus.NEEDS_HUMAN_DECISION.value
            esc = detail["escalation_request"]
            assert esc is not None
            assert esc["reason"] in {"oscillation_detected", "non_converging_errors"}

            resolve_resp = await client.post(
                f"/api/runs/{run_id}/resolve",
                json={
                    "escalation_id": esc["escalation_id"],
                    "run_id": run_id,
                    "selected_option_id": "opt_accept_current",
                    "decided_by": "gv_huong_dan",
                    "approve_as_is": True,
                    "notes": "Chấp nhận dự toán ngoại lệ.",
                },
            )
            assert resolve_resp.status_code == 200
            resolved_detail = resolve_resp.json()
            assert resolved_detail["status"] == WorkflowStatus.AWAITING_FINAL_APPROVAL.value

            approve_resp = await client.post(
                f"/api/runs/{run_id}/approve",
                json={"approved": True, "decided_by": "gv_huong_dan"},
            )
            assert approve_resp.status_code == 200
            assert approve_resp.json()["status"] == WorkflowStatus.COMPLETED.value
    finally:
        await manager.shutdown()


@pytest.mark.asyncio
async def test_api_4_budget_exceeded_graceful_escalation_no_http_500(tmp_path: Path) -> None:
    """Scenario 4: Tiny max_cost_usd triggers graceful NEEDS_HUMAN_DECISION, never HTTP 500."""
    scripted = _ScriptedLLM(
        selected_agents=["document", "finance", "design"],
        finance_sequence=[_compliant_finance_payload()],
    )
    # Each LLM call costs 0.002, while max_cost_usd is 0.0001 -> trips immediately & safely
    manager = await _make_test_manager(tmp_path, scripted, cost_per_call=0.002)
    app = create_app(run_manager=manager)

    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            create = await client.post(
                "/api/runs",
                json={
                    "user_request": "Lập kế hoạch, dự toán và poster Hội thảo AI 2026.",
                    "experiment_config": {"max_cost_usd": 0.0001},
                },
            )
            assert create.status_code == 202
            run_id = create.json()["run_id"]
            await manager.wait_for_run(run_id)

            detail_resp = await client.get(f"/api/runs/{run_id}")
            assert detail_resp.status_code == 200
            detail = detail_resp.json()
            assert detail["status"] == WorkflowStatus.NEEDS_HUMAN_DECISION.value
            assert detail["escalation_request"] is not None
            assert detail["escalation_request"]["reason"] == "budget_exceeded"
            assert RoomStatus.ESCALATED.value in detail["room_statuses"].values()
    finally:
        await manager.shutdown()


@pytest.mark.asyncio
async def test_api_5_per_agent_tier2_short_circuit_and_rate_limit_backoff(
    tmp_path: Path,
) -> None:
    """Scenario 5: Tier 2 skips ONLY finance (failed Tier 1) while still reviewing document,
    plus complete_structured JSON self-correction and 429 exponential backoff."""
    # Part A: Per-agent Tier 2 short-circuit in parallel Document + Finance run
    scripted = _ScriptedLLM(
        selected_agents=["document", "finance"],
        finance_sequence=[_violating_finance_payload(), _compliant_finance_payload()],
    )
    manager = await _make_test_manager(tmp_path, scripted)
    try:
        summary = await manager.start_run(
            user_request="Soạn kế hoạch và dự toán 25 triệu cho Hội thảo AI 2026."
        )
        detail = await manager.wait_for_run(summary.run_id)
        assert detail.status == WorkflowStatus.AWAITING_FINAL_APPROVAL
        assert len(detail.review_reports) == 2

        # Round 1: finance failed Tier 1 -> skipped in Tier 2; document passed Tier 1 -> reviewed!
        r1 = detail.review_reports[0]
        assert r1.status == "FAIL"
        assert r1.tier2_skipped_agents == ["finance"]
        # Reviewer LLM was called in BOTH Round 1 (for document) and Round 2 (for all)
        assert scripted.calls["reviewer"] == 2
        assert detail.review_reports[1].tier2_skipped_agents == []
    finally:
        await manager.shutdown()

    # Part B: 429 RateLimitError exponential backoff retry in LiteLLMClient
    attempts = 0

    async def _rate_limited_completion(**kwargs: Any) -> dict[str, Any]:
        nonlocal attempts
        attempts += 1
        if attempts <= 2:
            raise litellm.RateLimitError(
                message="429 Too Many Requests",
                llm_provider="gemini",
                model="gemini/gemini-2.5-flash",
            )
        return {
            "model": kwargs.get("model", "gemini/gemini-2.5-flash"),
            "choices": [{"message": {"content": '{"title": "Recovered", "count": 1}'}}],
            "usage": {"prompt_tokens": 30, "completion_tokens": 10, "total_tokens": 40},
        }

    class _MiniSchema(BaseModel):
        title: str
        count: int

    fast_settings = Settings(llm_max_rate_limit_retries=3, llm_retry_base_delay_seconds=0.0)
    client = LiteLLMClient(
        fast_settings,
        acompletion_fn=_rate_limited_completion,
        cost_calculator_fn=lambda _r: 0.001,
    )
    tracker = client.create_budget_tracker("run_429_retry", max_cost_usd=0.1)
    parsed, res = await client.complete_structured(
        role=ModelRole.FAST,
        messages=[{"role": "user", "content": "test 429"}],
        response_model=_MiniSchema,
        budget_tracker=tracker,
    )
    assert attempts == 3
    assert parsed == _MiniSchema(title="Recovered", count=1)
    assert res.total_tokens == 40


def test_api_6_postgres_checkpointer_survives_run_manager_restart(tmp_path: Path) -> None:
    """Scenario 5: Real AsyncPostgresSaver resumes interrupt() across a full RunManager restart."""
    if not _is_postgres_port_open():
        pytest.skip(
            "PostgreSQL container not running on localhost:5432. "
            "Start Docker Desktop and run `docker compose up -d`."
        )

    async def _run_restart_test() -> None:
        settings = Settings()
        scripted = _ScriptedLLM(selected_agents=["document"])
        llm_client = LiteLLMClient(
            settings,
            acompletion_fn=scripted,
            cost_calculator_fn=lambda _resp: 0.002,
        )
        storage = ArtifactStorage(base_dir=tmp_path / "pg_storage")

        # Instance 1: start run and pause at human_approval_gate in PostgreSQL
        mgr1 = RunManager(
            settings=settings,
            llm_client=llm_client,
            registry=create_default_registry(),
            artifact_storage=storage,
            use_postgres_checkpointer=True,
            allow_db_fallback=False,
        )
        await mgr1.startup()
        assert mgr1.using_postgres_checkpointer is True
        try:
            summary = await mgr1.start_run(
                user_request="Soạn kế hoạch Hội thảo Khoa học AI 2026 (test Postgres checkpoint)."
            )
            run_id = summary.run_id
            paused = await mgr1.wait_for_run(run_id)
            assert paused.status == WorkflowStatus.AWAITING_FINAL_APPROVAL
            assert all(a.approved is False for a in paused.artifacts)
        finally:
            await mgr1.shutdown()

        # Instance 2: brand-new RunManager simulating FastAPI restart -> resume from PostgreSQL!
        mgr2 = RunManager(
            settings=settings,
            llm_client=llm_client,
            registry=create_default_registry(),
            artifact_storage=storage,
            use_postgres_checkpointer=True,
            allow_db_fallback=False,
        )
        await mgr2.startup()
        assert mgr2.using_postgres_checkpointer is True
        try:
            restored = await mgr2.get_run_detail(run_id)
            assert restored.status == WorkflowStatus.AWAITING_FINAL_APPROVAL
            assert len(restored.artifacts) == 1
            assert restored.artifacts[0].approved is False

            completed = await mgr2.approve_run(
                run_id,
                approved=True,
                decided_by="restart_verifier",
                notes="Resumed cleanly from PostgreSQL AsyncPostgresSaver.",
            )
            assert completed.status == WorkflowStatus.COMPLETED
            assert completed.artifacts[0].approved is True

            archived = await mgr2.get_archived_result(run_id)
            assert archived is not None
            assert archived.approved_by == "restart_verifier"
        finally:
            await mgr2.shutdown()

    if sys.platform == "win32":
        loop = asyncio.SelectorEventLoop()
        try:
            loop.run_until_complete(_run_restart_test())
        finally:
            loop.close()
    else:
        asyncio.run(_run_restart_test())


@pytest.mark.asyncio
async def test_complete_structured_self_corrects_malformed_json() -> None:
    """LiteLLMClient.complete_structured() retries on invalid JSON and accounts total usage."""

    class _MiniSchema(BaseModel):
        title: str
        count: int

    responses = [
        "NOT VALID JSON {{{",
        '{"title": "Missing count"}',
        '```json\n{"title": "Fixed", "count": 3}\n```',
    ]
    call_idx = 0

    async def _flaky_completion(**kwargs: Any) -> dict[str, Any]:
        nonlocal call_idx
        content = responses[call_idx]
        call_idx += 1
        return {
            "model": kwargs.get("model", "mock/model"),
            "choices": [{"message": {"content": content}}],
            "usage": {"prompt_tokens": 50, "completion_tokens": 20, "total_tokens": 70},
        }

    client = LiteLLMClient(
        Settings(),
        acompletion_fn=_flaky_completion,
        cost_calculator_fn=lambda _r: 0.001,
    )
    tracker = client.create_budget_tracker("run_struct_retry", max_cost_usd=0.1)

    parsed, res = await client.complete_structured(
        role=ModelRole.FAST,
        messages=[{"role": "user", "content": "Return title and count"}],
        response_model=_MiniSchema,
        budget_tracker=tracker,
        max_format_retries=2,
    )

    assert parsed == _MiniSchema(title="Fixed", count=3)
    assert call_idx == 3
    assert res.total_tokens == 210
    assert res.cost_usd == pytest.approx(0.003)
    snap = await tracker.snapshot()
    assert snap.call_count == 3


@pytest.mark.asyncio
async def test_api_7_historical_run_detail_recovered_without_checkpoint(tmp_path: Path) -> None:
    """GET /api/runs/{id} recovers EventBrief, reviews, and artifacts even without a checkpoint."""
    storage = ArtifactStorage(base_dir=tmp_path / "storage_recovery")
    scripted = _ScriptedLLM(selected_agents=["document", "finance", "design"])
    mgr1 = RunManager(
        settings=Settings(),
        llm_client=LiteLLMClient(
            Settings(),
            acompletion_fn=scripted,
            cost_calculator_fn=lambda _r: 0.001,
        ),
        registry=create_default_registry(),
        artifact_storage=storage,
        use_postgres_checkpointer=False,
        allow_db_fallback=True,
    )
    await mgr1.startup()
    try:
        summary = await mgr1.start_run(
            user_request=(
                "Lập trọn bộ kế hoạch, dự toán 25.000.000 VNĐ và poster cho Hội thảo AI 2026 "
                "quy mô 120 đại biểu."
            )
        )
        run_id = summary.run_id
        paused = await mgr1.wait_for_run(run_id)
        assert paused.event_brief is not None
        original_brief_hash = paused.event_brief.brief_hash
        assert len(paused.active_artifacts) == 4
        saved_summary = await mgr1._get_run_summary(run_id)
        assert saved_summary is not None
    finally:
        await mgr1.shutdown()

    # Simulate a fresh RunManager with an empty MemorySaver (no LangGraph checkpoint for run_id)
    mgr2 = RunManager(
        settings=Settings(),
        llm_client=LiteLLMClient(
            Settings(),
            acompletion_fn=scripted,
            cost_calculator_fn=lambda _r: 0.001,
        ),
        registry=create_default_registry(),
        artifact_storage=storage,
        use_postgres_checkpointer=False,
        allow_db_fallback=True,
    )
    await mgr2.startup()
    try:
        mgr2._memory_runs[run_id] = saved_summary
        # 1) Snapshot recovery (run_detail.json)
        app = create_app(run_manager=mgr2, use_postgres_checkpointer=False)
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get(f"/api/runs/{run_id}")
            assert resp.status_code == 200
            body = resp.json()
            assert body["event_brief"] is not None
            assert len(body["review_reports"]) >= 1
            assert len(body["active_artifacts"]) == 4

            # 2) Pure disk recovery (remove run_detail.json, recover from files + events.jsonl)
            snap_file = storage.base_dir / "runs" / run_id / "run_detail.json"
            assert snap_file.is_file()
            snap_file.unlink()

            resp2 = await client.get(f"/api/runs/{run_id}")
            assert resp2.status_code == 200
            body2 = resp2.json()
            assert body2["event_brief"] is not None
            assert body2["event_brief"]["brief_hash"] == original_brief_hash
            assert body2["event_brief"]["budget_vnd"] == 25_000_000
            assert len(body2["review_reports"]) >= 1
            assert len(body2["active_artifacts"]) == 4
            assert body2["routing_plan"] is not None
    finally:
        await mgr2.shutdown()
