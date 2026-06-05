# Decisions And Tradeoffs

## FastAPI vs Flask vs Django REST

Recommendation: FastAPI.

FastAPI is the right default for this assignment because request validation, OpenAPI docs, file upload handling, and response models are built in. Flask would be lighter but require more glue. Django REST would be solid but too heavy for a small extraction service.

Tradeoff: FastAPI makes the happy path very concise, but the service layer still needs to stay framework-independent enough to test without HTTP.

## SQLite + SQLAlchemy vs SQLModel vs Postgres

Recommendation: SQLite + SQLAlchemy 2.0.

SQLite is acceptable in the prompt and gives a no-setup local demo. SQLAlchemy keeps models explicit and makes a future Postgres move straightforward. SQLModel is appealing because it merges Pydantic and ORM concepts, but the assignment benefits from clearly separating API schemas from persistence models.

Tradeoff: SQLite is not the right production database for concurrent ingestion, but it is the right take-home choice.

## PyMuPDF vs pypdf vs pdfplumber

Recommendation: PyMuPDF.

PyMuPDF is fast and page-aware, which matters because page markers improve LLM extraction and traceability. `pypdf` is lighter but can be weaker on layout. `pdfplumber` is useful for tables but adds complexity that is not central to the assignment.

Tradeoff: none of these solve scanned PDFs. The app returns `422` for no extractable text and documents OCR as future work.

## Structured Outputs vs JSON Mode vs Prompt-Only JSON

Recommendation: OpenAI Structured Outputs.

The extractor needs reliable machine-readable clauses, so schema adherence matters more than free-form reasoning. JSON mode only guarantees valid JSON, not the expected fields. Prompt-only JSON is brittle and wastes prompt space repeating schema details.

Tradeoff: strict schemas need to stay simple. The clause model uses primitive fields and nullable spans instead of deeply nested provenance objects.

## Synchronous Request vs Background Job

Recommendation: synchronous for v1.

The assignment needs an end-to-end flow in a few hours. A background worker would be more production-ready, but it adds queue setup, status transitions, retry semantics, and polling endpoints.

Tradeoff: large files can take long enough to hit client/server timeouts. The README calls out a queue as the first production improvement.

## Limit/Offset vs Cursor Pagination

Recommendation: limit/offset.

Limit/offset is easy to understand, easy to test, and sufficient for a SQLite-backed take-home. Cursor pagination is better under high write volume and large datasets, but it would add unnecessary mechanics here.

Tradeoff: offset pagination can drift if many rows are inserted between page requests.
