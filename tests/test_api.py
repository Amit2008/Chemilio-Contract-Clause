from collections.abc import Generator

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.routes import get_llm_extractor
from app.db.models import Base
from app.db.session import get_db
from app.main import app
from app.schemas.extraction import Clause, LLMExtractionResult


class FakeExtractor:
    def extract(self, document_text: str) -> LLMExtractionResult:
        return LLMExtractionResult(
            clauses=[
                Clause(
                    clause_id=1,
                    title="Payment",
                    clause_type="payment",
                    text="Customer shall pay Vendor within thirty days.",
                )
            ],
        )


def build_client() -> TestClient:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine)

    def override_get_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_llm_extractor] = lambda: FakeExtractor()
    return TestClient(app)


def teardown_function() -> None:
    app.dependency_overrides.clear()


def test_extract_and_retrieve_txt_document() -> None:
    client = build_client()

    response = client.post(
        "/api/extract",
        files={
            "file": (
                "contract.txt",
                b"Customer shall pay Vendor within thirty days.",
                "text/plain",
            )
        },
    )

    assert response.status_code == 201
    payload = response.json()
    assert payload["metadata"]["filename"] == "contract.txt"
    assert payload["metadata"]["clause_count"] == 1
    assert "model" not in payload["metadata"]
    assert "input_tokens" not in payload["metadata"]
    assert "status" not in payload["metadata"]
    assert "confidence" not in payload["clauses"][0]
    assert "evidence" not in payload["clauses"][0]
    document_id = payload["metadata"]["document_id"]

    retrieved = client.get(f"/api/extractions/{document_id}")
    assert retrieved.status_code == 200
    assert retrieved.json()["clauses"][0]["clause_type"] == "payment"

    listed = client.get("/api/extractions?limit=10&offset=0")
    assert listed.status_code == 200
    assert listed.json()["total"] == 1


def test_unsupported_file_returns_400() -> None:
    client = build_client()

    response = client.post(
        "/api/extract",
        files={"file": ("contract.exe", b"hello", "application/octet-stream")},
    )

    assert response.status_code == 400


def test_missing_extraction_returns_404() -> None:
    client = build_client()

    response = client.get("/api/extractions/00000000-0000-0000-0000-000000000000")

    assert response.status_code == 404


def test_invalid_pagination_returns_422() -> None:
    client = build_client()

    response = client.get("/api/extractions?limit=101&offset=0")

    assert response.status_code == 422
