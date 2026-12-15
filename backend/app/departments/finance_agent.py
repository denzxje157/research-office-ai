"""Finance Department Agent: dinh_muc_chi.json -> FAST LLM -> openpyxl formulas -> Storage."""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from app.departments.base import (
    BaseDepartmentAgent,
    DepartmentExecutionContext,
    DepartmentRunResult,
    make_telemetry_event,
)
from app.schemas.common import AgentId, Language, ModelRole, RoomId, RoomStatus
from app.schemas.state import ResearchOfficeState
from app.tools.finance_builder import (
    BudgetLineItem,
    build_budget_xlsx,
    load_spending_norms,
)


class FinanceProposal(BaseModel):
    """Structured budget line items proposed by FAST LLM before deterministic Excel math."""

    model_config = ConfigDict(extra="forbid")

    items: list[BudgetLineItem] = Field(..., min_length=1)


class FinanceDepartmentAgent(BaseDepartmentAgent):
    """Generates Excel budget workbooks with real formulas (=D*E, =SUM) and norm compliance."""

    agent_id = AgentId.FINANCE
    room_id = RoomId.FINANCE
    description = (
        "Builds itemized Excel budget estimates (.xlsx) with real Excel formulas, "
        "spending-norm citations (dinh_muc_chi.json), and deterministic arithmetic."
    )
    dependencies: tuple[AgentId, ...] = ()

    async def run(
        self,
        state: ResearchOfficeState,
        context: DepartmentExecutionContext,
    ) -> DepartmentRunResult:
        if state.event_brief is None:
            raise ValueError("FinanceDepartmentAgent requires state.event_brief.")

        brief = state.event_brief
        events = [
            make_telemetry_event(
                run_id=state.run_id,
                event_type="room_status_changed",
                room_id=self.room_id,
                status=RoomStatus.RUNNING,
                message="Đang đọc bảng định mức chi và lập dự toán kinh phí...",
                retry_count=context.retry_attempt,
            )
        ]

        # 1. Lookup template + load spending norms
        templates = await context.template_repo.search(
            department_id=AgentId.FINANCE,
            language=brief.language,
            query=f"dự toán kinh phí {brief.title}",
            top_k=1,
        )
        template_id = templates[0].template_id if templates else None
        template_path = Path(templates[0].file_path) if templates else None
        if template_path is not None and not template_path.is_file():
            template_path = None

        norms = load_spending_norms(context.norms_path)

        patch_block = ""
        if context.retry_issues:
            patch_lines = [
                f"- [{iss.error_signature}] {iss.message} -> {iss.instruction}"
                for iss in context.retry_issues
            ]
            patch_block = (
                "\nTargeted patch instructions from Reviewer (MUST FIX ALL):\n"
                + "\n".join(patch_lines)
            )

        # 2. Call FAST_MODEL to propose itemized budget lines with rule_id / source_id
        messages = [
            {
                "role": "system",
                "content": (
                    "You are the Finance Department of ResearchOffice AI. "
                    "Propose itemized budget line items as JSON: "
                    "{items: [{item_name, unit, quantity, unit_price_vnd, rule_id, source_id, "
                    "notes}]}. Every line MUST include a valid rule_id from spending_norms "
                    "or source_id from EventBrief.citations. Do NOT calculate totals yourself — "
                    "Python/openpyxl will compute all formulas."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"EventBrief:\n{json.dumps(brief.canonical_payload(), ensure_ascii=False)}\n"
                    f"SpendingNorms:\n{norms.model_dump_json()}"
                    f"{patch_block}"
                ),
            },
        ]

        proposal, llm_res = await context.llm_client.complete_structured(
            role=ModelRole.FAST,
            messages=messages,
            response_model=FinanceProposal,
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
                message="Đã đề xuất danh mục chi từ LLM (FAST_MODEL); đang tính công thức Excel.",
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

        # 3. Deterministic openpyxl build with real Excel formulas
        base_name = "DuToan_VN" if brief.language == Language.VI else "Budget_EN"
        suffix = f"_v{context.artifact_version}" if context.artifact_version > 1 else ""
        filename = f"{base_name}{suffix}.xlsx"
        out_path = context.artifact_storage.prepare_path(state.run_id, self.agent_id, filename)

        report = build_budget_xlsx(
            brief,
            proposal.items,
            out_path,
            template_path=template_path,
            norms_path=context.norms_path,
        )

        # 4. Register unapproved artifact with SHA-256 and budget telemetry
        artifact = context.artifact_storage.register_artifact(
            run_id=state.run_id,
            producer_agent=self.agent_id,
            artifact_type="xlsx",
            file_path=report.file_path,
            brief_hash=brief.brief_hash,
            template_id=template_id,
            version=context.artifact_version,
            metadata={
                "detailed_budget_total_vnd": report.total_estimated_vnd,
                "approved_budget_cap_vnd": report.approved_budget_vnd,
                "exceeds_total_budget": report.exceeds_total_budget,
                "norm_violation_count": report.norm_violation_count,
                "sum_formula": report.sum_formula,
            },
        )

        events.append(
            make_telemetry_event(
                run_id=state.run_id,
                event_type="room_status_changed",
                room_id=self.room_id,
                status=RoomStatus.COMPLETED,
                message=(
                    f"Đã xuất {artifact.filename} (Tổng: {report.total_estimated_vnd:,.0f} VNĐ, "
                    f"công thức {report.sum_formula})."
                ),
                retry_count=context.retry_attempt,
                artifacts=[artifact.file_path],
            )
        )

        return DepartmentRunResult(
            agent_id=self.agent_id,
            artifacts=[artifact],
            telemetry_events=events,
            cost_usd=llm_res.cost_usd,
            summary=f"Generated {artifact.filename} (total={report.total_estimated_vnd:,.0f} VND).",
        )
