"""ArtifactStorage managing run output directories, SHA-256 checksums, and unapproved artifacts."""

from __future__ import annotations

import hashlib
import mimetypes
import re
import uuid
from pathlib import Path
from typing import Any

from app.schemas.artifact import DepartmentArtifact
from app.schemas.common import AgentId

_SAFE_SEGMENT_RE = re.compile(r"[^A-Za-z0-9._-]+")

_DEFAULT_MIME_TYPES: dict[str, str] = {
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".html": "text/html",
    ".json": "application/json",
    ".svg": "image/svg+xml",
    ".md": "text/markdown",
}


def _sanitize_segment(segment: str) -> str:
    cleaned = _SAFE_SEGMENT_RE.sub("_", segment.strip())
    if not cleaned or cleaned in {".", ".."}:
        raise ValueError(f"Invalid storage path segment: '{segment}'.")
    return cleaned


class ArtifactStorage:
    """Manages deterministic run artifact directories: storage/runs/{run_id}/{department_id}/..."""

    def __init__(self, base_dir: Path | str | None = None) -> None:
        if base_dir is None:
            # Default to backend/storage
            base_dir = Path(__file__).resolve().parent.parent.parent / "storage"
        self.base_dir = Path(base_dir).resolve()

    def department_dir(self, run_id: str, department_id: AgentId | str) -> Path:
        """Return (and create) storage/runs/{run_id}/{department_id}."""
        dept_str = department_id.value if isinstance(department_id, AgentId) else str(department_id)
        target = self.base_dir / "runs" / _sanitize_segment(run_id) / _sanitize_segment(dept_str)
        target.mkdir(parents=True, exist_ok=True)
        return target

    def prepare_path(self, run_id: str, department_id: AgentId | str, filename: str) -> Path:
        """Return safe absolute output path inside storage/runs/{run_id}/{department_id}/."""
        safe_name = _sanitize_segment(Path(filename).name)
        return self.department_dir(run_id, department_id) / safe_name

    @staticmethod
    def compute_sha256(file_path: Path | str) -> str:
        """Compute SHA-256 hex digest of a file on disk."""
        path = Path(file_path)
        hasher = hashlib.sha256()
        with path.open("rb") as fh:
            for chunk in iter(lambda: fh.read(65536), b""):
                hasher.update(chunk)
        return hasher.hexdigest()

    @staticmethod
    def infer_mime_type(file_path: Path) -> str:
        """Resolve MIME type for a generated artifact."""
        suffix = file_path.suffix.lower()
        if suffix in _DEFAULT_MIME_TYPES:
            return _DEFAULT_MIME_TYPES[suffix]
        guessed, _ = mimetypes.guess_type(str(file_path))
        return guessed or "application/octet-stream"

    def register_artifact(
        self,
        *,
        run_id: str,
        producer_agent: AgentId,
        artifact_type: str,
        file_path: Path | str,
        brief_hash: str,
        template_id: str | None = None,
        version: int = 1,
        metadata: dict[str, Any] | None = None,
        mime_type: str | None = None,
        artifact_id: str | None = None,
    ) -> DepartmentArtifact:
        """Hash an existing output file and return a DepartmentArtifact with approved=False."""
        path = Path(file_path).resolve()
        if not path.is_file():
            raise FileNotFoundError(f"Cannot register missing artifact file: {path}")

        checksum = self.compute_sha256(path)
        resolved_mime = mime_type or self.infer_mime_type(path)

        return DepartmentArtifact(
            artifact_id=artifact_id or f"art_{uuid.uuid4().hex[:12]}",
            run_id=run_id,
            producer_agent=producer_agent,
            artifact_type=artifact_type,
            filename=path.name,
            file_path=str(path),
            mime_type=resolved_mime,
            version=version,
            brief_hash=brief_hash,
            template_id=template_id,
            checksum_sha256=checksum,
            metadata=dict(metadata or {}),
            approved=False,
        )

    def save_bytes(
        self,
        *,
        run_id: str,
        producer_agent: AgentId,
        artifact_type: str,
        filename: str,
        data: bytes,
        brief_hash: str,
        template_id: str | None = None,
        version: int = 1,
        metadata: dict[str, Any] | None = None,
        mime_type: str | None = None,
    ) -> DepartmentArtifact:
        """Write raw bytes to run storage and return an unapproved DepartmentArtifact."""
        target = self.prepare_path(run_id, producer_agent, filename)
        target.write_bytes(data)
        return self.register_artifact(
            run_id=run_id,
            producer_agent=producer_agent,
            artifact_type=artifact_type,
            file_path=target,
            brief_hash=brief_hash,
            template_id=template_id,
            version=version,
            metadata=metadata,
            mime_type=mime_type,
        )
