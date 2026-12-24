from datetime import datetime
from typing import Any, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator


class QueryRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    query: str = Field(..., min_length=3, max_length=2000)
    session_id: UUID = Field(default_factory=uuid4)
    top_k: int = Field(default=5, ge=1, le=20)
    filters: dict[str, Any] | None = Field(default=None)

    @field_validator("query")
    @classmethod
    def query_must_not_be_blank(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("La requête ne peut pas être vide.")
        return value.strip()


class ChunkCitation(BaseModel):
    model_config = ConfigDict(frozen=True)

    chunk_id: str
    source: str
    page: int
    score: float = Field(..., ge=0.0, le=1.0)
    content: str


class QueryResponse(BaseModel):
    session_id: UUID
    answer: str
    citations: list[ChunkCitation]
    latency_ms: float


class HealthCheckResponse(BaseModel):
    status: Literal["ok", "degraded"]
    postgres: bool
    qdrant: bool
    reranker_loaded: bool
    timestamp: datetime
