from dataclasses import dataclass


@dataclass(frozen=True)
class TextChunk:
    chunk_id: int
    text: str
    char_start: int
    char_end: int


def chunk_text(text: str, max_chars: int, overlap_chars: int) -> list[TextChunk]:
    if len(text) <= max_chars:
        return [TextChunk(chunk_id=1, text=text, char_start=0, char_end=len(text))]

    chunks: list[TextChunk] = []
    start = 0
    chunk_id = 1
    while start < len(text):
        end = min(start + max_chars, len(text))
        if end < len(text):
            paragraph_break = text.rfind("\n\n", start, end)
            if paragraph_break > start + (max_chars // 2):
                end = paragraph_break
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(TextChunk(chunk_id=chunk_id, text=chunk, char_start=start, char_end=end))
            chunk_id += 1
        if end >= len(text):
            break
        start = max(end - overlap_chars, 0)
    return chunks
