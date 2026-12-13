"""Storage layer: TemplateRepository (PostgreSQL + pgvector) and ArtifactStorage."""

from app.storage.artifact_storage import ArtifactStorage
from app.storage.template_store import (
    EMBEDDING_DIM,
    TemplateRecord,
    TemplateRepository,
    compute_deterministic_embedding,
)

__all__ = [
    "ArtifactStorage",
    "EMBEDDING_DIM",
    "TemplateRecord",
    "TemplateRepository",
    "compute_deterministic_embedding",
]
