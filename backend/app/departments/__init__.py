"""Specialist department plugins and dynamic DepartmentRegistry."""

from app.departments.base import (
    BaseDepartmentAgent,
    DepartmentExecutionContext,
    DepartmentRegistry,
    DepartmentRunResult,
    make_telemetry_event,
    parse_llm_json,
)
from app.departments.design_agent import (
    BackgroundImageProvider,
    ConfigurableImageAPIProvider,
    DesignCopyProposal,
    DesignDepartmentAgent,
    LocalCleanBackgroundProvider,
)
from app.departments.document_agent import DocumentDepartmentAgent
from app.departments.finance_agent import FinanceDepartmentAgent, FinanceProposal


def create_default_registry(
    background_provider: BackgroundImageProvider | None = None,
) -> DepartmentRegistry:
    """Create a DepartmentRegistry pre-loaded with Phase 3 core specialist plugins."""
    registry = DepartmentRegistry()
    registry.register(DocumentDepartmentAgent())
    registry.register(FinanceDepartmentAgent())
    registry.register(DesignDepartmentAgent(background_provider=background_provider))
    return registry


__all__ = [
    "BackgroundImageProvider",
    "BaseDepartmentAgent",
    "ConfigurableImageAPIProvider",
    "DepartmentExecutionContext",
    "DepartmentRegistry",
    "DepartmentRunResult",
    "DesignCopyProposal",
    "DesignDepartmentAgent",
    "DocumentDepartmentAgent",
    "FinanceDepartmentAgent",
    "FinanceProposal",
    "LocalCleanBackgroundProvider",
    "create_default_registry",
    "make_telemetry_event",
    "parse_llm_json",
]
