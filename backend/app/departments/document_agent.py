"""Document Department Agent: TemplateRepository -> STRONG LLM -> docxtpl -> ArtifactStorage."""

from __future__ import annotations

import json
from pathlib import Path

from app.departments.base import (
    BaseDepartmentAgent,
    DepartmentExecutionContext,
    DepartmentRunResult,
    make_telemetry_event,
)
from app.schemas.common import AgentId, Language, ModelRole, RoomId, RoomStatus
from app.schemas.state import ResearchOfficeState
from app.tools.document_builder import DocumentNarrative, build_plan_docx


class DocumentDepartmentAgent(BaseDepartmentAgent):
    """Generates administrative plan .docx files bound strictly to EventBrief facts."""

    agent_id = AgentId.DOCUMENT
    room_id = RoomId.DOCUMENT
    description = (
        "Drafts administrative event/research plans (.docx) via docxtpl with canonical "
        "date, time, location, and approved budget cap locked from EventBrief."
    )
    dependencies: tuple[AgentId, ...] = ()

    async def run(
        self,
        state: ResearchOfficeState,
        context: DepartmentExecutionContext,
    ) -> DepartmentRunResult:
        if state.event_brief is None:
            raise ValueError("DocumentDepartmentAgent requires state.event_brief.")

        brief = state.event_brief
        events = [
            make_telemetry_event(
                run_id=state.run_id,
                event_type="room_status_changed",
                room_id=self.room_id,
                status=RoomStatus.RUNNING,
                message="Đang tra cứu biểu mẫu và soạn kế hoạch hành chính...",
                retry_count=context.retry_attempt,
            )
        ]

        # 1. Lookup template from TemplateRepository
        templates = await context.template_repo.search(
            department_id=AgentId.DOCUMENT,
            language=brief.language,
            query=f"kế hoạch {brief.title}",
            top_k=1,
        )
        template_id = templates[0].template_id if templates else None
        template_path = Path(templates[0].file_path) if templates else None
        if template_path is not None and not template_path.is_file():
            template_path = None

        # 2. Call STRONG_MODEL via LiteLLM to draft narrative sections (JSON)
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
                    "You are the Document Department of ResearchOffice AI. "
                    "Return ONLY a valid JSON object matching DocumentNarrative schema: "
                    "{document_number (Vietnamese administrative format like '01/KH-NCKH', "
                    "NEVER use underscores or codes like DOC_AI_2026), "
                    "issue_location (province/city only, e.g. 'Đồng Nai', NEVER the university "
                    "name), issue_date ('ngày DD tháng MM năm YYYY'), "
                    "objectives (3-4 academic/event goals), "
                    "contents (3-4 substantive event program sessions/activities), "
                    "schedule: [{stt, timeline (DD/MM/YYYY or DD/MM - DD/MM/YYYY, NEVER ISO "
                    "YYYY-MM-DD), task, owner, deliverable}], "
                    "budget_note, implementation_notes}. "
                    "STRICT ANTI-PROMPT-BLEED RULE: objectives (Section I) and contents "
                    "(Section II) MUST describe the academic/professional goals and program "
                    "sessions of the event itself. NEVER copy meta-instructions given to AI "
                    "(such as 'Lập trọn bộ kế hoạch', 'Lập bảng dự toán kinh phí', or "
                    "'Thiết kế poster truyền thông') into objectives or contents. "
                    "Do NOT alter canonical EventBrief facts (date, time, location, budget)."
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

        narrative, llm_res = await context.llm_client.complete_structured(
            role=ModelRole.STRONG,
            messages=messages,
            response_model=DocumentNarrative,
            budget_tracker=context.budget_tracker,
            temperature=state.experiment_config.temperature,
            seed=state.experiment_config.seed,
        )

        events.append(
            make_telemetry_event(
                run_id=state.run_id,
                event_type="llm_call",
                room_id=self.room_id,
                status=RoomStatus.RUNNING,
                message="Đã sinh nội dung kế hoạch từ LLM (STRONG_MODEL).",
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

        # 3. Deterministic docxtpl build (locks EventBrief facts)
        base_name = "KeHoach_VN" if brief.language == Language.VI else "Plan_EN"
        suffix = f"_v{context.artifact_version}" if context.artifact_version > 1 else ""
        filename = f"{base_name}{suffix}.docx"
        out_path = context.artifact_storage.prepare_path(state.run_id, self.agent_id, filename)

        built_path = build_plan_docx(
            brief,
            narrative,
            out_path,
            template_path=template_path,
        )

        # 4. Register unapproved artifact with SHA-256
        artifact = context.artifact_storage.register_artifact(
            run_id=state.run_id,
            producer_agent=self.agent_id,
            artifact_type="docx",
            file_path=built_path,
            brief_hash=brief.brief_hash,
            template_id=template_id,
            version=context.artifact_version,
            metadata={
                "approved_budget_cap_vnd": brief.budget_vnd,
                "language": brief.language.value,
            },
        )

        events.append(
            make_telemetry_event(
                run_id=state.run_id,
                event_type="room_status_changed",
                room_id=self.room_id,
                status=RoomStatus.COMPLETED,
                message=f"Đã xuất tệp kế hoạch {artifact.filename}.",
                retry_count=context.retry_attempt,
                artifacts=[artifact.file_path],
            )
        )

        return DepartmentRunResult(
            agent_id=self.agent_id,
            artifacts=[artifact],
            telemetry_events=events,
            cost_usd=llm_res.cost_usd,
            summary=f"Generated {artifact.filename} (v{artifact.version}).",
        )
