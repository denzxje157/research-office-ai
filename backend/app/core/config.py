"""Application settings loaded from environment variables (.env)."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.schemas.common import ExperimentMode, ModelRole


class Settings(BaseSettings):
    """Centralized configuration for ResearchOffice AI backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- LiteLLM Model Routing ---
    orchestrator_model: str = Field(default="deepseek/deepseek-chat")
    fast_model: str = Field(default="deepseek/deepseek-chat")
    strong_model: str = Field(default="anthropic/claude-3-5-sonnet-20241022")
    vision_model: str = Field(default="openai/gpt-4o-mini")
    local_ollama_base_url: str = Field(default="http://localhost:11434")
    ollama_disable_thinking: bool = Field(default=False)
    ollama_max_concurrency: int = Field(default=1, ge=1, le=16)

    # --- Guardrails, Budget Cap & Reproducibility ---
    max_retries: int = Field(default=2, ge=0, le=2)
    max_cost_usd_per_run: float = Field(default=1.0, gt=0.0)
    llm_temperature: float = Field(default=0.2, ge=0.0, le=2.0)
    llm_seed: int = Field(default=42)
    llm_timeout_seconds: int = Field(default=60, gt=0)
    llm_request_timeout_seconds: float = Field(default=180.0, gt=0.0)
    llm_max_rate_limit_retries: int = Field(default=3, ge=0, le=10)
    llm_retry_base_delay_seconds: float = Field(default=1.0, ge=0.0)
    experiment_mode: ExperimentMode = Field(default=ExperimentMode.E_MULTI_FULL)

    # --- Database & CORS ---
    database_url: str = Field(
        default="postgresql+asyncpg://researchoffice:dev_change_me_only@localhost:5432/researchoffice_db"
    )
    cors_origins: str = Field(default="http://localhost:3000,http://127.0.0.1:3000")

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse comma-separated CORS_ORIGINS into a clean list of allowed origins."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    def get_model_for_role(self, role: ModelRole) -> str:
        """Resolve configured LiteLLM model identifier for a logical role."""
        mapping = {
            ModelRole.ORCHESTRATOR: self.orchestrator_model,
            ModelRole.FAST: self.fast_model,
            ModelRole.STRONG: self.strong_model,
            ModelRole.VISION: self.vision_model,
        }
        return mapping[role]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
