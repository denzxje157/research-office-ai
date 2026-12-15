"""Snapshot persistence & disk recovery helpers for runs without Postgres checkpoints."""

from __future__ import annotations

import hashlib
import json
import mimetypes
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import openpyxl

from app.schemas.api import RecoveredEventBrief, RunDetailResponse, RunSummary
from app.schemas.artifact import DepartmentArtifact
from app.schemas.common import AgentId, Language, RoomId, RoomStatus, TaskType, WorkflowStatus
from app.schemas.escalation import EscalationOption, EscalationRequest
from app.schemas.event_brief import EventBrief
from app.schemas.review import ReviewIssue, ReviewReport
from app.schemas.routing import ExecutionStage, RoutingPlan
from app.schemas.telemetry import TelemetryEvent
from app.validators.deterministic import DeterministicValidator

_VERSION_SUFFIX_RE = re.compile(r"^(?P<stem>.+?)_v(?P<ver>\d+)$")
_POSTER_META_RE = re.compile(r'id="poster-metadata"[^>]*>(.*?)</script>', re.DOTALL)
_ATTENDEE_RE = re.compile(
    r"(\d{2,5})\s*(?:đại biểu|khách mời|người tham dự|attendees)",
    re.IGNORECASE,
)
_ROUTING_LIST_RE = re.compile(r"\[([^\]]+)\]")
_DEPARTMENT_DIRS: dict[str, AgentId] = {
    "document": AgentId.DOCUMENT,
    "finance": AgentId.FINANCE,
    "design": AgentId.DESIGN,
    "research": AgentId.RESEARCH,
    "competition": AgentId.COMPETITION,
    "media": AgentId.MEDIA,
    "video": AgentId.VIDEO,
    "spatial": AgentId.SPATIAL,
}
_ARTIFACT_EXT_TYPE: dict[str, tuple[str, str]] = {
    ".docx": ("docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
    ".xlsx": ("xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
    ".png": ("png", "image/png"),
    ".pdf": ("pdf", "application/pdf"),
}


def snapshot_path_for_run(base_dir: Path, run_id: str) -> Path:
    """Return path to persisted JSON snapshot for a run."""
    return base_dir / "runs" / run_id / "run_detail.json"


def save_run_detail_snapshot(base_dir: Path, detail: RunDetailResponse) -> Path:
    """Persist full RunDetailResponse to storage/runs/{run_id}/run_detail.json atomically."""
    path = snapshot_path_for_run(base_dir, detail.run_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(".json.tmp")
    tmp_path.write_text(detail.model_dump_json(indent=2), encoding="utf-8")
    tmp_path.replace(path)
    return path


def load_run_detail_snapshot(base_dir: Path, run_id: str) -> RunDetailResponse | None:
    """Load persisted RunDetailResponse snapshot if present and valid."""
    path = snapshot_path_for_run(base_dir, run_id)
    if not path.is_file():
        return None
    try:
        return RunDetailResponse.model_validate_json(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _load_events_jsonl(run_dir: Path) -> list[TelemetryEvent]:
    jsonl_path = run_dir / "events.jsonl"
    if not jsonl_path.is_file():
        return []
    events: list[TelemetryEvent] = []
    for line in jsonl_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        try:
            events.append(TelemetryEvent.model_validate_json(stripped))
        except Exception:
            continue
    return events


def _extract_poster_meta(run_dir: Path) -> dict[str, Any]:
    design_dir = run_dir / "design"
    if not design_dir.is_dir():
        return {}
    html_files = sorted(design_dir.glob("*.html"), key=lambda p: p.stat().st_mtime, reverse=True)
    for html_file in html_files:
        try:
            raw = html_file.read_text(encoding="utf-8")
            match = _POSTER_META_RE.search(raw)
            if match:
                data = json.loads(match.group(1).strip())
                if isinstance(data, dict):
                    data["_html_path"] = str(html_file)
                    return data
        except Exception:
            continue
    return {}


def _extract_xlsx_meta(run_dir: Path) -> dict[str, Any]:
    finance_dir = run_dir / "finance"
    if not finance_dir.is_dir():
        return {}
    xlsx_files = sorted(finance_dir.glob("*.xlsx"), key=lambda p: p.stat().st_mtime, reverse=True)
    for xlsx_file in xlsx_files:
        wb = None
        try:
            wb = openpyxl.load_workbook(xlsx_file, data_only=False)
            ws = wb.active
            info: dict[str, Any] = {
                "organization_unit": ws["C2"].value,
                "event_name": ws["C3"].value,
                "event_date_display": ws["C4"].value,
                "event_time": ws["C5"].value,
                "location": ws["C6"].value,
                "budget_vnd": ws["C7"].value,
            }
            if "_META" in wb.sheetnames:
                for row in wb["_META"].iter_rows(values_only=True):
                    if row and len(row) >= 2 and row[0] and row[0] != "key":
                        info[str(row[0])] = row[1]
            return info
        except Exception:
            continue
        finally:
            if wb is not None:
                wb.close()
    return {}


def _parse_display_date_to_iso(raw: Any) -> str | None:
    if not raw:
        return None
    text = str(raw).strip()
    if re.match(r"^\d{4}-\d{2}-\d{2}$", text):
        return text
    m = re.match(r"^(\d{2})/(\d{2})/(\d{4})$", text)
    if m:
        return f"{m.group(3)}-{m.group(2)}-{m.group(1)}"
    return text


def _recover_event_brief(
    run_dir: Path,
    summary: RunSummary,
    poster_meta: dict[str, Any],
    xlsx_meta: dict[str, Any],
) -> EventBrief | None:
    title = (
        poster_meta.get("event_name")
        or xlsx_meta.get("event_name")
        or (summary.user_request[:120] if summary.user_request else None)
    )
    if not title:
        return None

    request_id = str(
        poster_meta.get("request_id")
        or xlsx_meta.get("request_id")
        or f"req_{summary.run_id}"
    )
    org_unit = str(
        poster_meta.get("organization_unit")
        or xlsx_meta.get("organization_unit")
        or "Trường Đại học Lạc Hồng"
    )
    event_date = _parse_display_date_to_iso(
        poster_meta.get("event_date_iso")
        or poster_meta.get("event_date")
        or xlsx_meta.get("event_date_display")
    )
    event_time = poster_meta.get("event_time") or xlsx_meta.get("event_time")
    location = poster_meta.get("location") or xlsx_meta.get("location")

    budget_vnd: float | None = None
    raw_budget = xlsx_meta.get("budget_vnd")
    if isinstance(raw_budget, int | float) and raw_budget >= 0:
        budget_vnd = float(raw_budget)

    attendee_count: int | None = None
    if summary.user_request:
        m_att = _ATTENDEE_RE.search(summary.user_request)
        if m_att:
            attendee_count = int(m_att.group(1))

    raw_lang = str(poster_meta.get("language") or xlsx_meta.get("language") or "vi").lower()
    language = Language(raw_lang) if raw_lang in ("vi", "en", "zh") else Language.VI

    has_doc = (run_dir / "document").is_dir() and any((run_dir / "document").glob("*.docx"))
    has_fin = (run_dir / "finance").is_dir() and any((run_dir / "finance").glob("*.xlsx"))
    has_des = (run_dir / "design").is_dir() and any((run_dir / "design").glob("*.png"))
    if has_des and not has_doc and not has_fin:
        task_type = TaskType.POSTER_ONLY
    elif has_doc or has_fin:
        task_type = TaskType.FULL_EVENT
    else:
        task_type = TaskType.CUSTOM

    raw_colors = poster_meta.get("brand_colors")
    valid_colors = [
        c for c in (raw_colors if isinstance(raw_colors, list) else [])
        if isinstance(c, str) and re.match(r"^#[0-9A-Fa-f]{6}$", c)
    ]

    return EventBrief(
        request_id=request_id,
        version=1,
        task_type=task_type,
        language=language,
        title=str(title),
        organization_unit=org_unit,
        event_date=event_date,
        event_time=str(event_time) if event_time else None,
        location=str(location) if location else None,
        attendee_count=attendee_count,
        budget_vnd=budget_vnd,
        brand_colors=valid_colors or ["#003366", "#F2A900"],
    )


def _recover_artifacts(
    run_dir: Path,
    summary: RunSummary,
    brief_hash: str,
    poster_meta: dict[str, Any],
) -> list[DepartmentArtifact]:
    if not run_dir.is_dir():
        return []

    raw_entries: list[tuple[str, int, DepartmentArtifact]] = []
    is_approved = summary.status == WorkflowStatus.COMPLETED
    html_path = poster_meta.get("_html_path")

    for dept_name, agent_id in _DEPARTMENT_DIRS.items():
        dept_dir = run_dir / dept_name
        if not dept_dir.is_dir():
            continue
        for file_path in sorted(dept_dir.iterdir(), key=lambda p: p.name):
            if not file_path.is_file():
                continue
            ext = file_path.suffix.lower()
            if ext not in _ARTIFACT_EXT_TYPE:
                continue
            artifact_type, default_mime = _ARTIFACT_EXT_TYPE[ext]
            mime_type = mimetypes.guess_type(file_path.name)[0] or default_mime

            m_ver = _VERSION_SUFFIX_RE.match(file_path.stem)
            if m_ver:
                logical_stem = m_ver.group("stem")
                version = int(m_ver.group("ver"))
            else:
                logical_stem = file_path.stem
                version = 1

            stable_key = f"{summary.run_id}:{dept_name}:{file_path.name}"
            art_id = f"art_{hashlib.sha1(stable_key.encode('utf-8')).hexdigest()[:12]}"
            meta: dict[str, Any] = {"recovered_from_disk": True}
            if agent_id == AgentId.DESIGN and html_path:
                meta["html_path"] = html_path
                meta["template_style"] = poster_meta.get("template_style", "academic_light")

            stat = file_path.stat()
            art = DepartmentArtifact(
                artifact_id=art_id,
                run_id=summary.run_id,
                producer_agent=agent_id,
                artifact_type=artifact_type,
                filename=file_path.name,
                file_path=str(file_path.resolve()),
                mime_type=mime_type,
                version=version,
                is_latest=True,
                superseded_by=None,
                brief_hash=brief_hash,
                checksum_sha256=_sha256_file(file_path),
                metadata=meta,
                approved=is_approved,
                created_at=datetime.fromtimestamp(stat.st_mtime, tz=UTC),
            )
            logical_key = f"{dept_name}:{logical_stem}:{ext}"
            raw_entries.append((logical_key, version, art))

    # Group by logical artifact slot so older versions are cleanly marked superseded
    grouped: dict[str, list[tuple[int, DepartmentArtifact]]] = {}
    for logical_key, ver, art in raw_entries:
        grouped.setdefault(logical_key, []).append((ver, art))

    artifacts: list[DepartmentArtifact] = []
    for group_items in grouped.values():
        group_items.sort(key=lambda item: item[0])
        latest_art = group_items[-1][1]
        for idx, (_ver, art) in enumerate(group_items):
            if idx < len(group_items) - 1:
                artifacts.append(
                    art.model_copy(
                        update={
                            "is_latest": False,
                            "superseded_by": latest_art.artifact_id,
                            "approved": False,
                        }
                    )
                )
            else:
                artifacts.append(art)

    return artifacts


def _recover_routing_plan(
    events: list[TelemetryEvent],
    event_brief: EventBrief | None,
    artifacts: list[DepartmentArtifact],
) -> RoutingPlan | None:
    selected: list[AgentId] = []
    for ev in events:
        if ev.room_id == RoomId.ORCHESTRATOR and "định tuyến" in ev.message.lower():
            match = _ROUTING_LIST_RE.search(ev.message)
            if match:
                raw_names = [
                    s.strip().strip("'\"")
                    for s in match.group(1).split(",")
                    if s.strip()
                ]
                for name in raw_names:
                    try:
                        ag = AgentId(name)
                        if ag not in selected:
                            selected.append(ag)
                    except ValueError:
                        continue
    if not selected:
        for art in artifacts:
            if art.producer_agent not in selected:
                selected.append(art.producer_agent)
    if not selected:
        return None

    all_specialists = [AgentId.DOCUMENT, AgentId.FINANCE, AgentId.DESIGN]
    skipped = [ag for ag in all_specialists if ag not in selected]
    return RoutingPlan(
        request_id=event_brief.request_id if event_brief else "recovered",
        selected_agents=selected,
        skipped_agents=skipped,
        execution_stages=[
            ExecutionStage(stage_index=1, agents=selected, parallel=len(selected) > 1)
        ],
        rationale="Khôi phục kế hoạch định tuyến từ nhật ký sự kiện và sản phẩm trên đĩa.",
    )


def _recover_review_reports_and_escalation(
    events: list[TelemetryEvent],
    summary: RunSummary,
    event_brief: EventBrief | None,
    all_artifacts: list[DepartmentArtifact],
    active_artifacts: list[DepartmentArtifact],
    norms_path: Path | None,
) -> tuple[list[ReviewReport], EscalationRequest | None]:
    def _validate_subset(subset: list[DepartmentArtifact], round_idx: int) -> list[ReviewIssue]:
        if event_brief is None or not subset:
            return []
        try:
            validator = DeterministicValidator(norms_path=norms_path)
            # Treat subset as latest during historical replay validation
            norm_subset = [a.model_copy(update={"is_latest": True}) for a in subset]
            rep = validator.validate_artifacts(
                run_id=summary.run_id,
                brief=event_brief,
                artifacts=norm_subset,
                round_index=round_idx,
            )
            return [
                iss
                for iss in rep.issues
                if iss.rule_code not in {"BRIEF_HASH_MISMATCH", "SUPERSEDED_ARTIFACT_IN_BATCH"}
            ]
        except Exception:
            return []

    latest_issues = _validate_subset(active_artifacts, round_idx=2)
    v1_artifacts = [a for a in all_artifacts if a.version == 1]
    v1_issues = _validate_subset(v1_artifacts or active_artifacts, round_idx=1)

    review_events = [ev for ev in events if ev.event_type == "review_completed"]
    reports: list[ReviewReport] = []
    for idx, ev in enumerate(review_events, start=1):
        meta = ev.metadata or {}
        report_id = str(meta.get("report_id") or f"rev_r{idx}_recovered")
        status_str = str(meta.get("status") or ("FAIL" if latest_issues else "PASS"))
        status_val = "FAIL" if status_str.upper() == "FAIL" else "PASS"
        tier2_skipped = [
            str(x) for x in meta.get("tier2_skipped_agents", []) if isinstance(x, str)
        ]
        round_issues = (
            (v1_issues if idx == 1 else latest_issues) if status_val == "FAIL" else []
        )
        if status_val == "FAIL" and not any(i.severity == "CRITICAL" for i in round_issues):
            target = (
                AgentId(tier2_skipped[0])
                if tier2_skipped and tier2_skipped[0] in {a.value for a in AgentId}
                else AgentId.FINANCE
            )
            round_issues = [
                ReviewIssue(
                    severity="CRITICAL",
                    source_layer="PYTHON_DETERMINISTIC",
                    target_agent=target,
                    field="review_round",
                    rule_code="RECOVERED_REVIEW_FAILURE",
                    message=ev.message,
                    instruction="Kiểm tra lại các tệp đầu ra của phòng bị đánh dấu lỗi ở vòng này.",
                )
            ]
        reports.append(
            ReviewReport(
                report_id=report_id,
                run_id=summary.run_id,
                round_index=idx,
                status=status_val,
                issues=round_issues,
                checked_artifacts=[a.artifact_id for a in active_artifacts],
                tier2_skipped_agents=tier2_skipped,
                summary=ev.message,
                created_at=ev.timestamp,
            )
        )

    escalation: EscalationRequest | None = None
    esc_events = [ev for ev in events if ev.event_type == "escalation_triggered"]
    if summary.status == WorkflowStatus.NEEDS_HUMAN_DECISION and esc_events:
        last_esc = esc_events[-1]
        raw_reason = str((last_esc.metadata or {}).get("reason") or "oscillation_detected")
        valid_reasons = {
            "max_retries_reached",
            "oscillation_detected",
            "non_converging_errors",
            "budget_exceeded",
            "unresolvable_conflict",
        }
        reason = raw_reason if raw_reason in valid_reasons else "oscillation_detected"
        try:
            triggered_agent = AgentId(last_esc.room_id.value)
        except ValueError:
            triggered_agent = None

        escalation = EscalationRequest(
            escalation_id=f"esc_{last_esc.event_id}",
            run_id=summary.run_id,
            reason=reason,  # type: ignore[arg-type]
            triggered_by_agent=triggered_agent,
            blocking_issues=[i for i in latest_issues if i.severity == "CRITICAL"],
            summary=last_esc.message,
            options=[
                EscalationOption(
                    option_id="override_budget_cap",
                    label="Điều chỉnh trần kinh phí EventBrief & chạy lại",
                    description=(
                        "Nới trần ngân sách sự kiện trong EventBrief rồi cho phòng liên quan "
                        "lập lại."
                    ),
                    action_type="override_brief",
                ),
                EscalationOption(
                    option_id="accept_current_draft",
                    label="Chấp nhận bản nháp hiện tại để chuyển duyệt cuối",
                    description="Bỏ qua lỗi còn lại và chuyển bộ hồ sơ sang Cổng duyệt cuối.",
                    action_type="accept_current",
                ),
                EscalationOption(
                    option_id="abort_run",
                    label="Dừng phiên làm việc",
                    description="Hủy bỏ phiên chạy hiện tại mà không lưu vào Kho kết quả.",
                    action_type="abort",
                ),
            ],
            created_at=last_esc.timestamp,
        )

    return reports, escalation


_HASH_IN_EVENT_RE = re.compile(r"hash=([0-9a-fA-F]{8,64})")


def _resolve_original_brief_hash(
    summary: RunSummary,
    poster_meta: dict[str, Any],
    xlsx_meta: dict[str, Any],
    events: list[TelemetryEvent],
) -> str | None:
    """Return authoritative original brief_hash from disk metadata, DB summary, or events.jsonl."""
    for candidate in (
        poster_meta.get("brief_hash"),
        xlsx_meta.get("brief_hash"),
        summary.brief_hash,
    ):
        if isinstance(candidate, str) and len(candidate.strip()) >= 8:
            return candidate.strip()
    for ev in events:
        if ev.room_id == RoomId.EVENT_BRIEF_STORE:
            m = _HASH_IN_EVENT_RE.search(ev.message)
            if m:
                return m.group(1)
    return None


def recover_run_detail_from_disk(
    base_dir: Path,
    summary: RunSummary,
    *,
    live_rooms: dict[str, RoomStatus] | None = None,
    norms_path: Path | None = None,
) -> RunDetailResponse:
    """Reconstruct complete RunDetailResponse from events.jsonl & generated artifacts on disk."""
    run_dir = base_dir / "runs" / summary.run_id
    events = _load_events_jsonl(run_dir)

    room_statuses: dict[str, RoomStatus] = {room.value: RoomStatus.IDLE for room in RoomId}
    for ev in events:
        if ev.event_type != "workflow_status_changed":
            room_statuses[ev.room_id.value] = ev.status
    if live_rooms:
        for r_key, r_val in live_rooms.items():
            if r_val != RoomStatus.IDLE:
                room_statuses[r_key] = r_val

    poster_meta = _extract_poster_meta(run_dir)
    xlsx_meta = _extract_xlsx_meta(run_dir)
    validated_brief = _recover_event_brief(run_dir, summary, poster_meta, xlsx_meta)
    original_hash = _resolve_original_brief_hash(summary, poster_meta, xlsx_meta, events)

    effective_hash = (
        original_hash
        or (validated_brief.brief_hash if validated_brief is not None else "unknown")
    )

    event_brief_out: EventBrief | RecoveredEventBrief | None = validated_brief
    if (
        validated_brief is not None
        and original_hash is not None
        and validated_brief.brief_hash != original_hash
    ):
        event_brief_out = RecoveredEventBrief(
            **validated_brief.model_dump(exclude={"brief_hash"}),
            brief_hash=original_hash,
        )

    all_artifacts = _recover_artifacts(run_dir, summary, effective_hash, poster_meta)
    active_artifacts = [a for a in all_artifacts if a.is_latest]
    artifact_history = [a for a in all_artifacts if not a.is_latest]

    routing_plan = _recover_routing_plan(events, validated_brief, all_artifacts)
    review_reports, escalation = _recover_review_reports_and_escalation(
        events,
        summary,
        validated_brief,
        all_artifacts,
        active_artifacts,
        norms_path,
    )

    total_in = sum(ev.input_tokens for ev in events)
    total_out = sum(ev.output_tokens for ev in events)
    total_cost = max(summary.total_cost_usd, sum(ev.estimated_cost_usd for ev in events))

    return RunDetailResponse(
        run_id=summary.run_id,
        status=summary.status,
        room_statuses=room_statuses,
        event_brief=event_brief_out,
        routing_plan=routing_plan,
        artifacts=all_artifacts,
        active_artifacts=active_artifacts,
        artifact_history=artifact_history,
        review_reports=review_reports,
        escalation_request=escalation,
        total_input_tokens=total_in,
        total_output_tokens=total_out,
        total_tokens=total_in + total_out,
        total_cost_usd=total_cost,
        created_at=summary.created_at,
        updated_at=summary.updated_at,
    )
