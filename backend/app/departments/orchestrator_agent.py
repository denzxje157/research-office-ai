"""Orchestrator Agent: extracts canonical EventBrief and builds adaptive RoutingPlan."""

from __future__ import annotations

import json
import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.core.llm_client import LiteLLMClient, RunBudgetTracker
from app.departments.base import DepartmentRegistry, make_telemetry_event
from app.schemas.common import AgentId, Language, ModelRole, RoomId, RoomStatus, TaskType
from app.schemas.event_brief import EventBrief, SourceCitation
from app.schemas.routing import RoutingPlan
from app.schemas.state import ResearchOfficeState
from app.schemas.telemetry import TelemetryEvent


class OrchestratorLLMResponse(BaseModel):
    """Structured JSON returned by the Orchestrator LLM."""

    model_config = ConfigDict(extra="forbid")

    task_type: TaskType = TaskType.FULL_EVENT
    language: Language = Language.VI
    title: str = Field(..., min_length=1)
    organization_unit: str = Field(default="Trường Đại học Lạc Hồng", min_length=1)
    event_date: str | None = None
    event_time: str | None = None
    location: str | None = None
    attendee_count: int | None = Field(default=None, ge=0)
    budget_vnd: float | None = Field(default=None, ge=0.0)
    project_code: str | None = None
    principal_investigator: str | None = None
    brand_colors: list[str] = Field(default_factory=lambda: ["#003366", "#F2A900"])
    selected_agents: list[AgentId] = Field(..., min_length=1)
    rationale: str = Field(..., min_length=1)


class OrchestratorResult(BaseModel):
    """Output of OrchestratorAgent.run()."""

    model_config = ConfigDict(extra="forbid")

    event_brief: EventBrief
    routing_plan: RoutingPlan
    telemetry_events: list[TelemetryEvent] = Field(default_factory=list)
    cost_usd: float = Field(default=0.0, ge=0.0)


class OrchestratorAgent:
    """Hub coordinator extracting EventBrief and adaptive RoutingPlan via ORCHESTRATOR model."""

    agent_id = AgentId.ORCHESTRATOR
    room_id = RoomId.ORCHESTRATOR

    async def run(
        self,
        *,
        user_request: str,
        state: ResearchOfficeState,
        registry: DepartmentRegistry,
        llm_client: LiteLLMClient,
        budget_tracker: RunBudgetTracker,
    ) -> OrchestratorResult:
        """Analyze user prompt, lock EventBrief JSON, and produce RoutingPlan."""
        events: list[TelemetryEvent] = [
            make_telemetry_event(
                run_id=state.run_id,
                event_type="room_status_changed",
                room_id=self.room_id,
                status=RoomStatus.RUNNING,
                message="Đang phân tích yêu cầu, trích xuất EventBrief và lập lộ trình...",
            )
        ]

        registered_agents = registry.list_agents()
        dept_catalog = [
            {
                "agent_id": dept.agent_id.value,
                "description": dept.description,
                "dependencies": [d.value for d in dept.dependencies],
            }
            for dept in registered_agents
        ]

        messages = [
            {
                "role": "system",
                "content": (
                    "You are the Orchestrator & Adaptive Router of ResearchOffice AI. "
                    "Analyze the user request and return ONLY a valid JSON object matching "
                    "OrchestratorLLMResponse: {task_type, language, title, organization_unit, "
                    "event_date (ISO YYYY-MM-DD), event_time, location, attendee_count, "
                    "budget_vnd, project_code, principal_investigator, brand_colors, "
                    "selected_agents, rationale}. "
                    "Select ONLY the departments strictly required by the user request."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Available departments:\n{json.dumps(dept_catalog, ensure_ascii=False)}\n\n"
                    f"User request:\n{user_request}"
                ),
            },
        ]

        parsed, llm_res = await llm_client.complete_structured(
            role=ModelRole.ORCHESTRATOR,
            messages=messages,
            response_model=OrchestratorLLMResponse,
            budget_tracker=budget_tracker,
            temperature=state.experiment_config.temperature,
            seed=state.experiment_config.seed,
        )

        events.append(
            make_telemetry_event(
                run_id=state.run_id,
                event_type="llm_call",
                room_id=self.room_id,
                status=RoomStatus.RUNNING,
                message="Đã trích xuất EventBrief và kế hoạch định tuyến từ LLM.",
                model_name=llm_res.requested_model,
                resolved_model=llm_res.resolved_model,
                input_tokens=llm_res.input_tokens,
                output_tokens=llm_res.output_tokens,
                latency_ms=llm_res.latency_ms,
                estimated_cost_usd=llm_res.cost_usd,
                metadata={"queue_wait_ms": llm_res.queue_wait_ms},
            )
        )

        request_id = f"req_{uuid.uuid4().hex[:10]}"

        event_brief = EventBrief(
            request_id=request_id,
            task_type=parsed.task_type,
            language=parsed.language,
            title=parsed.title,
            organization_unit=parsed.organization_unit,
            event_date=parsed.event_date,
            event_time=parsed.event_time,
            location=parsed.location,
            attendee_count=parsed.attendee_count,
            budget_vnd=parsed.budget_vnd,
            project_code=parsed.project_code,
            principal_investigator=parsed.principal_investigator,
            brand_colors=parsed.brand_colors,
            citations=[
                SourceCitation(
                    source_id="SRC_USER_PROMPT",
                    title="Yêu cầu gốc từ người dùng",
                    reference=f"user_prompt:{request_id}",
                    excerpt=user_request[:240],
                )
            ],
        )

        all_registered_ids = registry.list_agent_ids()

        if state.experiment_config.enable_routing:
            # Deduplicate while preserving registry order and keeping only registered departments
            selected_set = {aid for aid in parsed.selected_agents if registry.has(aid)}
            selected_agents = [aid for aid in all_registered_ids if aid in selected_set]
            if not selected_agents:
                selected_agents = list(all_registered_ids)
            skipped_agents = [aid for aid in all_registered_ids if aid not in selected_agents]
            rationale = parsed.rationale
        else:
            # Config D (Static Multi-Agent): invoke every registered department unconditionally
            selected_agents = list(all_registered_ids)
            skipped_agents = []
            rationale = (
                "Static routing mode (enable_routing=False): invoking all registered departments."
            )

        execution_stages = registry.compute_execution_stages(selected_agents)
        routing_plan = RoutingPlan(
            request_id=request_id,
            selected_agents=selected_agents,
            skipped_agents=skipped_agents,
            execution_stages=execution_stages,
            rationale=rationale,
        )

        events.append(
            make_telemetry_event(
                run_id=state.run_id,
                event_type="room_status_changed",
                room_id=RoomId.EVENT_BRIEF_STORE,
                status=RoomStatus.COMPLETED,
                message=(
                    f"Đã khóa EventBrief v{event_brief.version} "
                    f"(hash={event_brief.brief_hash[:12]})."
                ),
            )
        )

        for skipped in skipped_agents:
            events.append(
                make_telemetry_event(
                    run_id=state.run_id,
                    event_type="room_status_changed",
                    room_id=RoomId.from_agent(skipped),
                    status=RoomStatus.SKIPPED,
                    message=f"Phòng {skipped.value} không cần thiết cho tác vụ này (bỏ qua).",
                )
            )

        events.append(
            make_telemetry_event(
                run_id=state.run_id,
                event_type="room_status_changed",
                room_id=self.room_id,
                status=RoomStatus.COMPLETED,
                message=(
                    f"Đã định tuyến {[a.value for a in selected_agents]} "
                    f"qua {len(execution_stages)} chặng."
                ),
            )
        )

        return OrchestratorResult(
            event_brief=event_brief,
            routing_plan=routing_plan,
            telemetry_events=events,
            cost_usd=llm_res.cost_usd,
        )
