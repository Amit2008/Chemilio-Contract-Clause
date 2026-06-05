# Legal Clause Extractor

FastAPI service for extracting structured legal clauses from uploaded contracts. It accepts PDF, DocX, and TXT files, extracts text, sends the text to OpenAI with a structured schema, validates the result with Pydantic, stores it in SQLite, and exposes retrieval endpoints.

This is intentionally scoped as a take-home implementation: clean core flow, useful documentation, and testable boundaries over production infrastructure.

## Quickstart

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Edit `.env` and set `OPENAI_API_KEY`.

```powershell
python -m uvicorn app.main:app --reload
```

Open API docs at `http://127.0.0.1:8000/docs`.

## Docker

```powershell
docker build -t clause-extractor .
docker run --env-file .env -p 8000:8000 clause-extractor
```

The default SQLite database is `./data/app.db`. Mount `./data` as a volume if you want persistence outside the container lifecycle.

## API Examples

Extract clauses:

```powershell
curl -X POST "http://127.0.0.1:8000/api/extract" ^
  -F "file=@sample-contract.txt"
```

Get one extraction:

```powershell
curl "http://127.0.0.1:8000/api/extractions/{document_id}"
```

List extractions:

```powershell
curl "http://127.0.0.1:8000/api/extractions?limit=20&offset=0"
```

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `OPENAI_API_KEY` | none | Required for live extraction |
| `OPENAI_MODEL` | `gpt-5.5` | Production extraction model |
| `OPENAI_REASONING_EFFORT` | `low` | Starting point for cost/latency |
| `DATABASE_URL` | `sqlite:///./data/app.db` | SQLAlchemy database URL |
| `MAX_UPLOAD_MB` | `10` | Upload limit |
| `CHUNK_MAX_CHARS` | `48000` | Approximate long-document chunk size |
| `CHUNK_OVERLAP_CHARS` | `2000` | Overlap to reduce split-clause risk |

## Architecture

```mermaid
sequenceDiagram
  participant Client
  participant API as FastAPI
  participant Parser as Document Parser
  participant LLM as OpenAI Responses API
  participant DB as SQLite

  Client->>API: POST /api/extract multipart file
  API->>Parser: extract text + page metadata
  Parser-->>API: normalized document text
  API->>API: chunk by pages/sections with overlap
  API->>LLM: extract clauses using JSON schema
  LLM-->>API: structured clauses + metadata
  API->>API: validate with Pydantic
  API->>DB: save extraction + clauses
  API-->>Client: extraction JSON
  Client->>API: GET /api/extractions/{document_id}
  API->>DB: fetch extraction
  API-->>Client: stored JSON
```

## Design Decisions And Tradeoffs

- FastAPI over Flask/Django REST: FastAPI gives request validation, generated docs, and concise upload endpoints with little ceremony.
- SQLite + SQLAlchemy over Postgres: SQLite keeps setup simple for a 4-5 hour assignment. SQLAlchemy keeps the data layer explicit and portable.
- PyMuPDF over pypdf/pdfplumber: PyMuPDF is fast and page-aware. The tradeoff is no OCR; scanned PDFs return a clear `422`.
- OpenAI Structured Outputs over JSON mode: schema-constrained output is more reliable and easier to validate. The tradeoff is stricter schema design.
- Synchronous extraction over background jobs: simpler demo and fewer moving parts. Production should use a queue and status endpoint.
- Limit/offset pagination over cursors: enough for SQLite and easy to review. Cursor pagination would be better for high-volume production data.

See `DECISIONS.md` and `AI_LOG.md` for the evaluation-focused discussion artifact.

## LLM Strategy

The extractor preserves page markers, chunks long text with overlap, asks OpenAI to return all substantive clauses, validates the response with Pydantic, and persists normalized clauses. If multiple chunks are used, duplicate exact clause text is removed and clause IDs are renumbered.

The default model is `gpt-5.5` for final extraction quality. For local smoke tests, set `OPENAI_MODEL` to a cheaper model your account supports, such as `gpt-4.1-mini`.

## Data Model

The API returns:

- `metadata`: document id, filename, file type, page count, clause count, and timestamp.
- `clauses`: ordered extracted clauses with id, title, type, and original clause text.

The database stores one `extractions` row and many `clauses` rows. Uploaded files are not persisted in v1; only the extracted text hash and structured clause results are stored.

To inspect stored data locally:

```powershell
python -c "import sqlite3; db=sqlite3.connect('data/app.db'); print(db.execute('select document_id, filename, file_type, page_count, raw_text_hash, created_at from extractions').fetchall()); print(db.execute('select document_id, clause_id, title, clause_type, text from clauses').fetchall())"
```

## Tests

```powershell
python -m pytest
```

The tests cover schema validation, endpoint happy/error paths, pagination validation, and persistence with a mocked LLM extractor. They intentionally do not call OpenAI.

## Demo

Start the server, then run:

```powershell
python demo/run_demo.py sample-contract.txt
```

The script uploads the included sample contract, prints the created extraction metadata, fetches it back, prints all retrieved clauses, and lists stored extractions. You can replace `sample-contract.txt` with the path to any local PDF, DocX, or TXT contract.

## Assumptions

- The service is evaluated as a local take-home artifact, not deployed production software.
- OpenAI credentials are supplied through environment variables.
- Text-based PDFs are in scope; OCR is not.
- Uploaded source documents are not stored.
- Clause boundaries are subjective, so the prompt prefers fewer complete clauses over aggressive sentence splitting.

## What I Would Improve With More Time

- Add a background job queue and `status` polling endpoint.
- Add OCR for scanned PDFs.
- Build a labeled evaluation set for clause boundary accuracy.
- Add a merge pass that reasons over adjacent chunk outputs.
- Add Alembic migrations and Postgres support.
- Add authentication, tenant isolation, and audit controls.
