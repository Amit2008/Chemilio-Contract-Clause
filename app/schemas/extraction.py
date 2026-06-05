from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


FileType = Literal["pdf", "docx", "txt"]
class Clause(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")

    clause_id: int = Field(ge=1)
    title: str | None = None
    clause_type: str = Field(min_length=1)
    text: str = Field(min_length=1)


class ExtractionMetadata(BaseModel):
    document_id: UUID
    filename: str
    file_type: FileType
    page_count: int | None = Field(default=None, ge=0)
    clause_count: int = Field(ge=0)
    created_at: datetime


class ExtractionResponse(BaseModel):
    metadata: ExtractionMetadata
    clauses: list[Clause]


class ExtractionSummary(BaseModel):
    document_id: UUID
    filename: str
    file_type: FileType
    clause_count: int = Field(ge=0)
    created_at: datetime


class ExtractionListResponse(BaseModel):
    items: list[ExtractionSummary]
    limit: int
    offset: int
    total: int


class LLMExtractionResult(BaseModel):
    clauses: list[Clause]
