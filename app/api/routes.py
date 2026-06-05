from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.schemas.extraction import ExtractionListResponse, ExtractionResponse
from app.services.document_parser import (
    DocumentParser,
    NoExtractableTextError,
    UnsupportedFileError,
)
from app.services.extraction_service import ExtractionService, FileTooLargeError
from app.services.llm_extractor import LLMExtractionError, OpenAIClauseExtractor

router = APIRouter(prefix="/api", tags=["extractions"])


def get_document_parser() -> DocumentParser:
    return DocumentParser()


def get_llm_extractor(settings: Annotated[Settings, Depends(get_settings)]) -> OpenAIClauseExtractor:
    return OpenAIClauseExtractor(settings)


def get_extraction_service(
    settings: Annotated[Settings, Depends(get_settings)],
    parser: Annotated[DocumentParser, Depends(get_document_parser)],
    extractor: Annotated[OpenAIClauseExtractor, Depends(get_llm_extractor)],
) -> ExtractionService:
    return ExtractionService(settings=settings, parser=parser, extractor=extractor)


@router.post(
    "/extract",
    response_model=ExtractionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def extract_document(
    file: Annotated[UploadFile, File(...)],
    db: Annotated[Session, Depends(get_db)],
    service: Annotated[ExtractionService, Depends(get_extraction_service)],
) -> ExtractionResponse:
    content = await file.read()
    if not content:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")

    try:
        return service.create_extraction(db, file.filename or "uploaded", content)
    except FileTooLargeError as exc:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail=str(exc)) from exc
    except UnsupportedFileError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except NoExtractableTextError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    except LLMExtractionError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.get("/extractions/{document_id}", response_model=ExtractionResponse)
def get_extraction(
    document_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    service: Annotated[ExtractionService, Depends(get_extraction_service)],
) -> ExtractionResponse:
    extraction = service.get_extraction(db, document_id)
    if extraction is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Extraction not found.")
    return extraction


@router.get("/extractions", response_model=ExtractionListResponse)
def list_extractions(
    db: Annotated[Session, Depends(get_db)],
    service: Annotated[ExtractionService, Depends(get_extraction_service)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ExtractionListResponse:
    return service.list_extractions(db, limit=limit, offset=offset)
