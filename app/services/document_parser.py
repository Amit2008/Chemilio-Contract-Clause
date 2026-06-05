from dataclasses import dataclass
from io import BytesIO
from pathlib import Path


class UnsupportedFileError(ValueError):
    pass


class NoExtractableTextError(ValueError):
    pass


@dataclass(frozen=True)
class ParsedDocument:
    filename: str
    file_type: str
    text: str
    page_count: int | None


class DocumentParser:
    supported_extensions = {".pdf", ".docx", ".txt"}

    def parse(self, filename: str, content: bytes) -> ParsedDocument:
        extension = Path(filename).suffix.lower()
        if extension not in self.supported_extensions:
            supported = ", ".join(sorted(self.supported_extensions))
            raise UnsupportedFileError(f"Unsupported file type '{extension}'. Supported: {supported}.")

        if extension == ".pdf":
            parsed = self._parse_pdf(filename, content)
        elif extension == ".docx":
            parsed = self._parse_docx(filename, content)
        else:
            parsed = self._parse_txt(filename, content)

        if not parsed.text.strip():
            raise NoExtractableTextError("No extractable text found; OCR is not implemented.")
        return parsed

    def _parse_pdf(self, filename: str, content: bytes) -> ParsedDocument:
        try:
            import fitz
        except ImportError as exc:
            raise RuntimeError("PyMuPDF is required to parse PDFs.") from exc

        doc = fitz.open(stream=content, filetype="pdf")
        pages: list[str] = []
        for index, page in enumerate(doc, start=1):
            page_text = normalize_whitespace(page.get_text("text"))
            if page_text:
                pages.append(f"[PAGE {index}]\n{page_text}")

        text = "\n\n".join(pages)
        return ParsedDocument(
            filename=filename,
            file_type="pdf",
            text=text,
            page_count=doc.page_count,
        )

    def _parse_docx(self, filename: str, content: bytes) -> ParsedDocument:
        try:
            from docx import Document
        except ImportError as exc:
            raise RuntimeError("python-docx is required to parse DocX files.") from exc

        document = Document(BytesIO(content))
        parts: list[str] = []
        for paragraph in document.paragraphs:
            text = normalize_whitespace(paragraph.text)
            if text:
                parts.append(text)
        for table in document.tables:
            for row in table.rows:
                cells = [normalize_whitespace(cell.text) for cell in row.cells]
                row_text = " | ".join(cell for cell in cells if cell)
                if row_text:
                    parts.append(row_text)

        return ParsedDocument(
            filename=filename,
            file_type="docx",
            text="\n\n".join(parts),
            page_count=None,
        )

    def _parse_txt(self, filename: str, content: bytes) -> ParsedDocument:
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError:
            text = content.decode("latin-1")
        return ParsedDocument(
            filename=filename,
            file_type="txt",
            text=normalize_text(text),
            page_count=None,
        )


def normalize_text(value: str) -> str:
    lines = [normalize_whitespace(line) for line in value.splitlines()]
    compact_lines = [line for line in lines if line]
    return "\n".join(compact_lines)


def normalize_whitespace(value: str) -> str:
    return " ".join(value.split())
