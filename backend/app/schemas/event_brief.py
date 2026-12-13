"""EventBrief — Single Source of Truth schema for all departments."""

import hashlib
import json
import re
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.common import Language, TaskType

_HEX_COLOR_PATTERN = re.compile(r"^#[0-9A-Fa-f]{6}$")


class SourceCitation(BaseModel):
    """Traceable citation record for facts extracted into EventBrief."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_id: str = Field(..., min_length=1, description="Unique identifier within the brief.")
    title: str = Field(..., min_length=1, description="Human-readable document or source title.")
    reference: str = Field(
        ...,
        min_length=1,
        description="File path, URL, regulation code, or user prompt reference.",
    )
    excerpt: str | None = Field(default=None, description="Relevant quoted snippet.")


class EventBrief(BaseModel):
    """Immutable-by-contract Single Source of Truth read by every department."""

    model_config = ConfigDict(extra="forbid")

    request_id: str = Field(..., min_length=1)
    version: int = Field(default=1, ge=1)
    task_type: TaskType
    language: Language = Language.VI
    title: str = Field(..., min_length=1)
    organization_unit: str = Field(default="Trường Đại học Lạc Hồng", min_length=1)
    event_date: str | None = Field(
        default=None,
        description="ISO YYYY-MM-DD or explicit date range string.",
    )
    event_time: str | None = None
    location: str | None = None
    attendee_count: int | None = Field(default=None, ge=0)
    budget_vnd: float | None = Field(default=None, ge=0.0)
    project_code: str | None = None
    principal_investigator: str | None = None
    brand_colors: list[str] = Field(default_factory=lambda: ["#003366", "#F2A900"])
    attachments: list[str] = Field(default_factory=list)
    citations: list[SourceCitation] = Field(default_factory=list)
    field_sources: dict[str, list[str]] = Field(
        default_factory=dict,
        description="Optional mapping from EventBrief field name to citation source_id list.",
    )
    brief_hash: str = Field(
        default="",
        description="Deterministic SHA-256 hex digest of canonical EventBrief content.",
    )

    @field_validator("brand_colors")
    @classmethod
    def validate_brand_colors(cls, colors: list[str]) -> list[str]:
        """Ensure every brand color is a valid 6-digit hex color code."""
        for color in colors:
            if not _HEX_COLOR_PATTERN.match(color):
                raise ValueError(f"Invalid hex color '{color}'. Expected format '#RRGGBB'.")
        return colors

    def canonical_payload(self) -> dict[str, Any]:
        """Return canonical JSON-serializable representation excluding brief_hash."""
        return self.model_dump(mode="json", exclude={"brief_hash"})

    def compute_brief_hash(self) -> str:
        """Compute deterministic SHA-256 hex digest from canonical content."""
        serialized = json.dumps(
            self.canonical_payload(),
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
        )
        return hashlib.sha256(serialized.encode("utf-8")).hexdigest()

    def next_version(self, **updates: Any) -> "EventBrief":
        """Return a new EventBrief with incremented version and recomputed brief_hash."""
        forbidden = {"version", "brief_hash"} & set(updates.keys())
        if forbidden:
            names = ", ".join(sorted(forbidden))
            raise ValueError(
                f"Cannot manually override {names} in next_version(); "
                "version increments automatically and brief_hash is recomputed."
            )
        payload = self.model_dump(exclude={"brief_hash"})
        payload.update(updates)
        payload["version"] = self.version + 1
        return EventBrief(**payload)

    @model_validator(mode="after")
    def validate_citations_and_hash(self) -> "EventBrief":
        """Verify citation integrity and compute or validate deterministic brief_hash."""
        seen_ids: set[str] = set()
        for citation in self.citations:
            if citation.source_id in seen_ids:
                raise ValueError(f"Duplicate citation source_id: '{citation.source_id}'.")
            seen_ids.add(citation.source_id)

        excluded_fields = {"citations", "field_sources", "brief_hash"}
        valid_fields = set(type(self).model_fields.keys()) - excluded_fields
        for field_name, source_ids in self.field_sources.items():
            if field_name not in valid_fields:
                raise ValueError(f"Unknown EventBrief field in field_sources: '{field_name}'.")
            for src_id in source_ids:
                if src_id not in seen_ids:
                    raise ValueError(
                        f"field_sources['{field_name}'] references unknown source_id '{src_id}'."
                    )

        expected_hash = self.compute_brief_hash()
        if not self.brief_hash:
            self.brief_hash = expected_hash
        elif self.brief_hash != expected_hash:
            raise ValueError(
                "Provided brief_hash does not match deterministic SHA-256 of EventBrief content."
            )
        return self
