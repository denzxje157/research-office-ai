"""FastAPI REST & SSE endpoints for ResearchOffice AI workflow runs."""

from __future__ import annotations

from fastapi import APIRouter, Header, HTTPException, Query, Request, status
from fastapi.responses import FileResponse, StreamingResponse

from app.schemas.api import (
    ApproveRunRequest,
    CreateRunRequest,
    RunDetailResponse,
    RunSummary,
)
from app.schemas.escalation import HumanResolution
from app.services.run_manager import RunManager

router = APIRouter(prefix="/api/runs", tags=["runs"])


def _get_manager(request: Request) -> RunManager:
    manager: RunManager | None = getattr(request.app.state, "run_manager", None)
    if manager is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="RunManager is not initialized.",
        )
    return manager


@router.post("", response_model=RunSummary, status_code=status.HTTP_202_ACCEPTED)
async def create_run(payload: CreateRunRequest, request: Request) -> RunSummary:
    """Create a new workflow run and start it asynchronously in the background."""
    manager = _get_manager(request)
    return await manager.start_run(
        user_request=payload.user_request,
        language=payload.language,
        attachments=payload.attachments,
        experiment_config=payload.experiment_config,
    )


@router.get("", response_model=list[RunSummary])
async def list_runs(
    request: Request,
    limit: int = Query(default=50, ge=1, le=200),
) -> list[RunSummary]:
    """List recent runs for history and Time-Travel Replay."""
    manager = _get_manager(request)
    return await manager.list_runs(limit=limit)


@router.get("/{run_id}", response_model=RunDetailResponse)
async def get_run(run_id: str, request: Request) -> RunDetailResponse:
    """Return full workflow status, 13-room status map, EventBrief, artifacts, reviews & cost."""
    manager = _get_manager(request)
    try:
        return await manager.get_run_detail(run_id)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/{run_id}/events")
async def stream_run_events(
    run_id: str,
    request: Request,
    from_index: int = Query(default=0, ge=0),
    last_event_id: str | None = Header(default=None, alias="Last-Event-ID"),
) -> StreamingResponse:
    """SSE endpoint replaying events.jsonl (with from_index / Last-Event-ID) then streaming live."""
    manager = _get_manager(request)
    try:
        await manager.get_run_detail(run_id)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    return StreamingResponse(
        manager.stream_events(
            run_id,
            from_index=from_index,
            last_event_id=last_event_id,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/{run_id}/resolve", response_model=RunDetailResponse)
async def resolve_escalation(
    run_id: str,
    resolution: HumanResolution,
    request: Request,
) -> RunDetailResponse:
    """Submit a HumanResolution to resume a paused human_escalation_gate."""
    manager = _get_manager(request)
    if resolution.run_id != run_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"resolution.run_id ('{resolution.run_id}') does not match path '{run_id}'.",
        )
    try:
        return await manager.resolve_escalation(run_id, resolution)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.post("/{run_id}/approve", response_model=RunDetailResponse)
async def approve_run(
    run_id: str,
    payload: ApproveRunRequest,
    request: Request,
) -> RunDetailResponse:
    """Submit final human approval to mark artifacts approved=True and archive to result_archive."""
    manager = _get_manager(request)
    try:
        return await manager.approve_run(
            run_id,
            approved=payload.approved,
            decided_by=payload.effective_reviewer,
            notes=payload.notes,
        )
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.get("/{run_id}/artifacts/{artifact_id}/download")
async def download_artifact(run_id: str, artifact_id: str, request: Request) -> FileResponse:
    """Download a real generated artifact (.docx, .xlsx, .png, .pdf) with traversal protection."""
    manager = _get_manager(request)
    try:
        file_path, filename, mime_type = await manager.get_artifact_download_info(
            run_id, artifact_id
        )
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    return FileResponse(path=str(file_path), filename=filename, media_type=mime_type)
