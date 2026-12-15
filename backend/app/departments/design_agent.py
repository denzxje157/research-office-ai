"""Design Department Agent: BackgroundImageProvider + strict PosterCopyPayload + Playwright."""

from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator, model_validator

from app.departments.base import (
    BaseDepartmentAgent,
    DepartmentExecutionContext,
    DepartmentRunResult,
    make_telemetry_event,
)
from app.schemas.common import AgentId, ModelRole, RoomId, RoomStatus
from app.schemas.event_brief import EventBrief
from app.schemas.state import ResearchOfficeState
from app.tools.design_renderer import (
    PosterRenderOptions,
    PosterTemplateStyle,
    render_poster_assets,
)

_BARE_ATTENDEE_CTA_RE = re.compile(
    r"^\s*\d+\s*(đại biểu|người|sinh viên|participants|attendees)\s*$",
    flags=re.IGNORECASE,
)


class BackgroundImageProvider(ABC):
    """Abstract provider for text-free poster background artwork."""

    @abstractmethod
    async def generate_background(
        self,
        *,
        brief: EventBrief,
        prompt: str,
        output_dir: Path,
    ) -> str | None:
        """Return a local file URI / image URL for text-free background, or None for CSS theme."""


class LocalCleanBackgroundProvider(BackgroundImageProvider):
    """Offline deterministic adapter using clean editorial theme (0 network calls)."""

    async def generate_background(
        self,
        *,
        brief: EventBrief,
        prompt: str,
        output_dir: Path,
    ) -> str | None:
        return None


class ConfigurableImageAPIProvider(BackgroundImageProvider):
    """Configurable provider delegating to an external Image API callback when configured."""

    def __init__(
        self,
        generator_fn: Callable[[EventBrief, str, Path], Awaitable[str | None]] | None = None,
    ) -> None:
        self._generator_fn = generator_fn

    async def generate_background(
        self,
        *,
        brief: EventBrief,
        prompt: str,
        output_dir: Path,
    ) -> str | None:
        if self._generator_fn is None:
            return None
        return await self._generator_fn(brief, prompt, output_dir)


class PosterCopyPayload(BaseModel):
    """Strict schema for poster copy (blocks technical codes, oversized strings, weak CTAs)."""

    model_config = ConfigDict(extra="forbid")

    template_style: PosterTemplateStyle = "academic_light"
    badge_label: str = Field(
        default="HỘI THẢO KHOA HỌC 2026",
        min_length=2,
        max_length=28,
        description="Natural short badge (max 28 chars). NEVER use underscores or codes (AI_2026).",
    )
    kicker: str = Field(
        default="THÔNG BÁO SỰ KIỆN",
        min_length=2,
        max_length=40,
        description="Short category kicker (max 40 chars); must not repeat the full event title.",
    )
    subtitle: str = Field(
        default="",
        max_length=130,
        description="Concise editorial lead subtitle (max 130 chars).",
    )
    highlights: list[str] = Field(
        default_factory=list,
        description="3-4 concise academic highlights (each max 95 chars).",
    )
    cta_text: str = Field(
        default="Quét mã QR để đăng ký tham dự",
        min_length=4,
        max_length=45,
        description="Actionable call-to-action (max 45 chars), e.g. 'Trân trọng kính mời!'.",
    )
    background_prompt: str = ""

    @model_validator(mode="before")
    @classmethod
    def accept_legacy_aliases(cls, data: Any) -> Any:
        """Accept legacy tag_label/attendee_label keys from older payloads cleanly."""
        if not isinstance(data, dict):
            return data
        payload = dict(data)
        if "tag_label" in payload and "badge_label" not in payload:
            payload["badge_label"] = payload.pop("tag_label")
        else:
            payload.pop("tag_label", None)
        if "attendee_label" in payload and "cta_text" not in payload:
            payload["cta_text"] = payload.pop("attendee_label")
        else:
            payload.pop("attendee_label", None)
        return payload

    @field_validator("badge_label")
    @classmethod
    def forbid_underscore_codes_in_badge(cls, value: str) -> str:
        cleaned = value.strip()
        if "_" in cleaned:
            raise ValueError(
                f"badge_label '{cleaned}' must not contain underscores or variable-style codes "
                "(use natural text such as 'HỘI THẢO KHOA HỌC 2026')."
            )
        return cleaned

    @field_validator("subtitle")
    @classmethod
    def forbid_subtitle_echoing_title(cls, value: str, info: ValidationInfo) -> str:
        cleaned = value.strip()
        event_name = (info.context or {}).get("event_name") if info.context else None
        if event_name and cleaned:
            norm_sub = re.sub(r"\s+", " ", cleaned).lower()
            norm_title = re.sub(r"\s+", " ", str(event_name)).strip().lower()
            if norm_sub == norm_title or norm_title in norm_sub:
                raise ValueError(
                    "subtitle must complement the headline and must not repeat event_name verbatim."
                )
        return cleaned

    @field_validator("highlights")
    @classmethod
    def validate_highlights(cls, items: list[str]) -> list[str]:
        cleaned = [item.strip() for item in items if item and item.strip()]
        if len(cleaned) > 4:
            raise ValueError(f"highlights must have at most 4 items, got {len(cleaned)}.")
        for idx, text in enumerate(cleaned, start=1):
            if len(text) > 95:
                raise ValueError(
                    f"highlights[{idx}] exceeds 95 characters ({len(text)} chars): '{text[:40]}...'"
                )
        return cleaned

    @field_validator("cta_text")
    @classmethod
    def validate_cta_text(cls, value: str) -> str:
        cleaned = value.strip()
        if _BARE_ATTENDEE_CTA_RE.match(cleaned):
            raise ValueError(
                f"cta_text '{cleaned}' must be a real call-to-action, not a bare attendee count."
            )
        return cleaned


# Backwards-compatible alias for Phase 3A/3B imports
DesignCopyProposal = PosterCopyPayload


class DesignDepartmentAgent(BaseDepartmentAgent):
    """Renders high-res Poster PNG and 1-page PDF via Playwright with local fonts & QR SVG."""

    agent_id = AgentId.DESIGN
    room_id = RoomId.DESIGN
    description = (
        "Creates publication-grade event posters (.png, .pdf) using 3 editorial templates, "
        "local Vietnamese fonts, offline QR SVG, and canonical EventBrief facts."
    )
    dependencies: tuple[AgentId, ...] = ()

    def __init__(self, background_provider: BackgroundImageProvider | None = None) -> None:
        self._default_bg_provider = background_provider or LocalCleanBackgroundProvider()

    async def run(
        self,
        state: ResearchOfficeState,
        context: DepartmentExecutionContext,
    ) -> DepartmentRunResult:
        if state.event_brief is None:
            raise ValueError("DesignDepartmentAgent requires state.event_brief.")

        brief = state.event_brief
        events = [
            make_telemetry_event(
                run_id=state.run_id,
                event_type="room_status_changed",
                room_id=self.room_id,
                status=RoomStatus.RUNNING,
                message="Đang thiết kế nội dung poster và render PNG/PDF qua Playwright...",
                retry_count=context.retry_attempt,
            )
        ]

        patch_block = ""
        if context.retry_issues:
            patch_lines = [
                f"- [{iss.error_signature}] {iss.message} -> {iss.instruction}"
                for iss in context.retry_issues
            ]
            patch_block = (
                "\nTargeted patch instructions from Reviewer (MUST FIX):\n"
                + "\n".join(patch_lines)
            )

        messages = [
            {
                "role": "system",
                "content": (
                    "You are the Design Department of ResearchOffice AI. "
                    "Return ONLY a valid JSON object matching PosterCopyPayload: "
                    "{template_style: 'academic_light'|'split_editorial'|'bold_conference', "
                    "badge_label (<=28 chars, NO underscores, NO code like AI_2026), "
                    "kicker (<=40 chars, do NOT repeat event title), "
                    "subtitle (<=130 chars), "
                    "highlights (3-4 substantive academic bullets, each <=95 chars, "
                    "do NOT write filler like 'Hỗ trợ 120 đại biểu'), "
                    "cta_text (<=45 chars, genuine call-to-action like "
                    "'Quét mã QR để đăng ký tham dự' or 'Trân trọng kính mời!'), "
                    "background_prompt}. "
                    "Choose 'academic_light' by default for academic/research conferences. "
                    "Never invent dates, times, or locations — Playwright binds them from "
                    "EventBrief."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"EventBrief:\n{json.dumps(brief.canonical_payload(), ensure_ascii=False)}"
                    f"{patch_block}"
                ),
            },
        ]

        copy, llm_res = await context.llm_client.complete_structured(
            role=ModelRole.FAST,
            messages=messages,
            response_model=PosterCopyPayload,
            budget_tracker=context.budget_tracker,
            temperature=state.experiment_config.temperature,
            seed=state.experiment_config.seed,
            validation_context={"event_name": brief.title},
        )

        events.append(
            make_telemetry_event(
                run_id=state.run_id,
                event_type="llm_call",
                room_id=self.room_id,
                status=RoomStatus.RUNNING,
                message=f"Đã sinh thông điệp thiết kế ({copy.template_style}) từ LLM.",
                model_name=llm_res.requested_model,
                resolved_model=llm_res.resolved_model,
                input_tokens=llm_res.input_tokens,
                output_tokens=llm_res.output_tokens,
                latency_ms=llm_res.latency_ms,
                estimated_cost_usd=llm_res.cost_usd,
                retry_count=context.retry_attempt,
                metadata={"queue_wait_ms": llm_res.queue_wait_ms},
            )
        )

        design_dir = context.artifact_storage.department_dir(state.run_id, self.agent_id)
        bg_provider = context.background_provider or self._default_bg_provider
        bg_url = await bg_provider.generate_background(
            brief=brief,
            prompt=copy.background_prompt,
            output_dir=design_dir,
        )

        suffix = f"_v{context.artifact_version}" if context.artifact_version > 1 else ""
        prefix = f"Poster_VN{suffix}"
        options = PosterRenderOptions(
            template_style=copy.template_style,
            subtitle=copy.subtitle,
            kicker=copy.kicker,
            badge_label=copy.badge_label,
            highlights=copy.highlights,
            background_image_url=bg_url,
            cta_text=copy.cta_text,
        )

        rendered = await render_poster_assets(
            brief,
            design_dir,
            filename_prefix=prefix,
            options=options,
            render_pdf=True,
        )

        template_id = f"tpl_poster_{copy.template_style}_v1"
        shared_meta = {
            "html_path": rendered.html_path,
            **rendered.metadata,
        }
        art_png = context.artifact_storage.register_artifact(
            run_id=state.run_id,
            producer_agent=self.agent_id,
            artifact_type="png",
            file_path=rendered.png_path,
            brief_hash=brief.brief_hash,
            template_id=template_id,
            version=context.artifact_version,
            metadata=shared_meta,
        )

        artifacts = [art_png]
        if rendered.pdf_path is not None:
            art_pdf = context.artifact_storage.register_artifact(
                run_id=state.run_id,
                producer_agent=self.agent_id,
                artifact_type="pdf",
                file_path=rendered.pdf_path,
                brief_hash=brief.brief_hash,
                template_id=template_id,
                version=context.artifact_version,
                metadata=shared_meta,
            )
            artifacts.append(art_pdf)

        events.append(
            make_telemetry_event(
                run_id=state.run_id,
                event_type="room_status_changed",
                room_id=self.room_id,
                status=RoomStatus.COMPLETED,
                message=(
                    f"Đã render poster {[a.filename for a in artifacts]} "
                    f"({copy.template_style})."
                ),
                retry_count=context.retry_attempt,
                artifacts=[a.file_path for a in artifacts],
            )
        )

        return DepartmentRunResult(
            agent_id=self.agent_id,
            artifacts=artifacts,
            telemetry_events=events,
            cost_usd=llm_res.cost_usd,
            summary=f"Rendered {[a.filename for a in artifacts]} ({copy.template_style}).",
        )
