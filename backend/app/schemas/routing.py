"""RoutingPlan schema produced by the Orchestrator (Adaptive Router)."""

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.common import AgentId


class ExecutionStage(BaseModel):
    """A single parallel or sequential execution stage in the workflow."""

    model_config = ConfigDict(extra="forbid")

    stage_index: int = Field(..., ge=0)
    agents: list[AgentId] = Field(..., min_length=1)
    parallel: bool = True

    @model_validator(mode="after")
    def validate_unique_agents(self) -> "ExecutionStage":
        """Disallow duplicate agents within the same stage."""
        if len(set(self.agents)) != len(self.agents):
            raise ValueError("Duplicate agents are not allowed within the same ExecutionStage.")
        return self


class RoutingPlan(BaseModel):
    """Adaptive routing plan determining which departments run and in what order."""

    model_config = ConfigDict(extra="forbid")

    request_id: str = Field(..., min_length=1)
    selected_agents: list[AgentId] = Field(..., min_length=1)
    skipped_agents: list[AgentId] = Field(default_factory=list)
    execution_stages: list[ExecutionStage] = Field(..., min_length=1)
    rationale: str = Field(..., min_length=1)

    @model_validator(mode="after")
    def validate_plan_consistency(self) -> "RoutingPlan":
        """Ensure selected/skipped agents are disjoint and match execution stages."""
        selected_set = set(self.selected_agents)
        skipped_set = set(self.skipped_agents)

        if len(selected_set) != len(self.selected_agents):
            raise ValueError("selected_agents must not contain duplicates.")
        if len(skipped_set) != len(self.skipped_agents):
            raise ValueError("skipped_agents must not contain duplicates.")

        overlap = selected_set & skipped_set
        if overlap:
            names = sorted(a.value for a in overlap)
            raise ValueError(f"Agents cannot be both selected and skipped: {names}.")

        staged_agents: list[AgentId] = []
        for stage in self.execution_stages:
            for agent in stage.agents:
                if agent not in selected_set:
                    raise ValueError(
                        f"Staged agent '{agent.value}' is not present in selected_agents."
                    )
                staged_agents.append(agent)

        if len(set(staged_agents)) != len(staged_agents):
            raise ValueError("An agent cannot be scheduled in multiple execution stages.")
        if set(staged_agents) != selected_set:
            missing = sorted(selected_set - set(staged_agents))
            raise ValueError(
                f"All selected_agents must appear in execution_stages; missing: {missing}."
            )
        return self
