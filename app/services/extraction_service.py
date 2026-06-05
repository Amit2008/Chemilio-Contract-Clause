import hashlib
from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import Settings
from app.db.models import Clause as ClauseModel
from app.db.models import Extraction as ExtractionModel
from app.schemas.extraction import (
    Clause,
    ExtractionListResponse,
    ExtractionMetadata,
    ExtractionResponse,
    ExtractionSummary,
    LLMExtractionResult,
)
from app.services.chunking import chunk_text
from app.services.document_parser import DocumentParser
from app.services.llm_extractor import OpenAIClauseExtractor


class FileTooLargeError(ValueError):
    pass


class ExtractionService:
    def __init__(
        self,
        settings: Settings,
        parser: DocumentParser,
        extractor: OpenAIClauseExtractor,
    ):
        self.settings = settings
        self.parser = parser
        self.extractor = extractor

    def create_extraction(self, db: Session, filename: str, content: bytes) -> ExtractionResponse:
        if len(content) > self.settings.max_upload_bytes:
            raise FileTooLargeError(f"File exceeds {self.settings.max_upload_mb} MB upload limit.")

        parsed = self.parser.parse(filename, content)
        document_id = uuid4()
        raw_text_hash = hashlib.sha256(parsed.text.encode("utf-8")).hexdigest()

        llm_result = self._extract_clauses(parsed.text)

        extraction = ExtractionModel(
            document_id=str(document_id),
            filename=parsed.filename,
            file_type=parsed.file_type,
            page_count=parsed.page_count,
            raw_text_hash=raw_text_hash,
            created_at=datetime.now(timezone.utc),
        )
        extraction.clauses = [
            ClauseModel(
                clause_id=clause.clause_id,
                title=clause.title,
                clause_type=clause.clause_type,
                text=clause.text,
            )
            for clause in llm_result.clauses
        ]
        db.add(extraction)
        db.commit()
        db.refresh(extraction)
        return self._to_response(extraction)

    def get_extraction(self, db: Session, document_id: UUID) -> ExtractionResponse | None:
        extraction = db.scalar(
            select(ExtractionModel)
            .where(ExtractionModel.document_id == str(document_id))
            .options(selectinload(ExtractionModel.clauses))
        )
        if extraction is None:
            return None
        return self._to_response(extraction)

    def list_extractions(self, db: Session, limit: int, offset: int) -> ExtractionListResponse:
        total = db.scalar(select(func.count()).select_from(ExtractionModel)) or 0
        extractions = db.scalars(
            select(ExtractionModel)
            .options(selectinload(ExtractionModel.clauses))
            .order_by(ExtractionModel.created_at.desc())
            .limit(limit)
            .offset(offset)
        ).all()
        return ExtractionListResponse(
            items=[
                ExtractionSummary(
                    document_id=UUID(extraction.document_id),
                    filename=extraction.filename,
                    file_type=extraction.file_type,
                    clause_count=len(extraction.clauses),
                    created_at=extraction.created_at,
                )
                for extraction in extractions
            ],
            limit=limit,
            offset=offset,
            total=total,
        )

    def _extract_clauses(self, text: str) -> LLMExtractionResult:
        chunks = chunk_text(
            text,
            max_chars=self.settings.chunk_max_chars,
            overlap_chars=self.settings.chunk_overlap_chars,
        )
        if len(chunks) == 1:
            result = self.extractor.extract(chunks[0].text)
            return LLMExtractionResult(
                clauses=self._renumber_clauses(result.clauses),
            )

        all_clauses: list[Clause] = []
        for chunk in chunks:
            chunk_prompt = (
                f"This is chunk {chunk.chunk_id} of {len(chunks)}. "
                "Extract only clauses supported by this chunk.\n\n"
                f"{chunk.text}"
            )
            result = self.extractor.extract(chunk_prompt)
            all_clauses.extend(result.clauses)

        return LLMExtractionResult(
            clauses=self._renumber_clauses(self._deduplicate_clauses(all_clauses)),
        )

    def _deduplicate_clauses(self, clauses: list[Clause]) -> list[Clause]:
        seen: set[str] = set()
        deduped: list[Clause] = []
        for clause in clauses:
            key = " ".join(clause.text.lower().split())
            if key in seen:
                continue
            seen.add(key)
            deduped.append(clause)
        return deduped

    def _renumber_clauses(self, clauses: list[Clause]) -> list[Clause]:
        return [
            clause.model_copy(update={"clause_id": index})
            for index, clause in enumerate(clauses, start=1)
        ]

    def _to_response(self, extraction: ExtractionModel) -> ExtractionResponse:
        clauses = [
            Clause(
                clause_id=clause.clause_id,
                title=clause.title,
                clause_type=clause.clause_type,
                text=clause.text,
            )
            for clause in extraction.clauses
        ]
        return ExtractionResponse(
            metadata=ExtractionMetadata(
                document_id=UUID(extraction.document_id),
                filename=extraction.filename,
                file_type=extraction.file_type,
                page_count=extraction.page_count,
                clause_count=len(clauses),
                created_at=extraction.created_at,
            ),
            clauses=clauses,
        )
