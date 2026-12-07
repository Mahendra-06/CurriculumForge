import io
from dataclasses import dataclass
from pathlib import Path

from docx import Document
from pypdf import PdfReader

from app.core.errors import AppError

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}
MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB


@dataclass
class TextChunk:
    chunk_no: int
    section_heading: str
    text: str


def extract_text_from_bytes(filename: str, data: bytes) -> str:
    """Extract plain text from PDF, DOCX, TXT, or MD bytes."""
    if not data:
        raise AppError("empty_file", "Uploaded file is empty", status_code=400)
    if len(data) > MAX_UPLOAD_BYTES:
        raise AppError("file_too_large", "Uploaded file exceeds 10 MB limit", status_code=413)

    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise AppError(
            "unsupported_file_type",
            f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
            status_code=400,
        )

    try:
        if ext == ".pdf":
            reader = PdfReader(io.BytesIO(data))
            text = "\n\n".join((page.extract_text() or "").strip() for page in reader.pages)
        elif ext == ".docx":
            doc = Document(io.BytesIO(data))
            text = "\n\n".join(p.text.strip() for p in doc.paragraphs if p.text.strip())
        else:
            text = data.decode("utf-8")
    except Exception as exc:
        raise AppError("unreadable_document", f"Could not extract text: {exc}", status_code=400) from exc

    cleaned = text.strip()
    if not cleaned:
        raise AppError("empty_document", "No readable text found in document", status_code=400)
    return cleaned


def chunk_text(
    text: str,
    *,
    document_title: str,
    target_words: int = 350,
    overlap_words: int = 50,
) -> list[TextChunk]:
    """Split document text into overlapping chunks preserving section headings."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    chunks: list[TextChunk] = []
    current_heading = "Overview"
    buffer_words: list[str] = []
    chunk_no = 0

    def _flush() -> None:
        nonlocal chunk_no, buffer_words
        if not buffer_words:
            return
        body = " ".join(buffer_words)
        chunks.append(
            TextChunk(
                chunk_no=chunk_no,
                section_heading=current_heading,
                text=f"[{document_title} — {current_heading}] {body}",
            )
        )
        chunk_no += 1
        buffer_words = buffer_words[-overlap_words:] if overlap_words > 0 else []

    for line in lines:
        # Heuristic heading detection (Markdown headings or short title-like lines)
        if line.startswith("#"):
            _flush()
            buffer_words = []
            current_heading = line.lstrip("#").strip()[:120] or current_heading
            continue

        words = line.split()
        buffer_words.extend(words)
        if len(buffer_words) >= target_words:
            _flush()

    if buffer_words:
        _flush()

    return chunks
