from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings
from app.db.models import Base
from app.schemas.extraction import Clause, LLMExtractionResult
from app.services.document_parser import DocumentParser
from app.services.extraction_service import ExtractionService


class FakeExtractor:
    def extract(self, document_text: str) -> LLMExtractionResult:
        return LLMExtractionResult(
            clauses=[
                Clause(
                    clause_id=99,
                    title="Confidentiality",
                    clause_type="confidentiality",
                    text="The parties shall keep information confidential.",
                )
            ],
        )


def test_service_persists_extraction_and_clauses() -> None:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine)
    db = SessionLocal()
    settings = Settings().model_copy(update={"openai_model": "test-model"})
    service = ExtractionService(settings, DocumentParser(), FakeExtractor())

    response = service.create_extraction(
        db,
        "contract.txt",
        b"The parties shall keep information confidential.",
    )

    assert response.metadata.filename == "contract.txt"
    assert response.metadata.clause_count == 1
    assert response.clauses[0].clause_id == 1
    assert response.clauses[0].clause_type == "confidentiality"

    stored = service.get_extraction(db, response.metadata.document_id)
    assert stored is not None
    assert stored.clauses[0].text == "The parties shall keep information confidential."
    db.close()
