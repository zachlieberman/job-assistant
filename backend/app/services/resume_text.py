"""Turn an uploaded resume into the plain text stored on a Resume row."""

import io
from pathlib import Path

from docx import Document
from docx.opc.exceptions import PackageNotFoundError
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.schemas import MAX_TEXT_LENGTH

MAX_UPLOAD_BYTES = 8 * 1024 * 1024
_TEXT_SUFFIXES = {".md", ".markdown", ".txt"}
_ALLOWED = _TEXT_SUFFIXES | {".pdf", ".docx"}


def extract_resume_text(filename: str, data: bytes) -> str:
    if len(data) > MAX_UPLOAD_BYTES:
        raise ValueError("File is too large (max 8 MB).")
    suffix = Path(filename or "").suffix.lower()
    if suffix not in _ALLOWED:
        raise ValueError("Upload a PDF, DOCX, or Markdown file.")
    if suffix in _TEXT_SUFFIXES:
        text = data.decode("utf-8-sig", errors="replace")
    elif suffix == ".docx":
        text = _docx_text(data)
    else:
        text = _pdf_text(data)
    text = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not text:
        raise ValueError("No text found in that file.")
    if len(text) > MAX_TEXT_LENGTH:
        raise ValueError(f"Extracted text is too long (max {MAX_TEXT_LENGTH} characters).")
    return text


def _docx_text(data: bytes) -> str:
    try:
        document = Document(io.BytesIO(data))
    except (PackageNotFoundError, ValueError) as exc:
        raise ValueError("Could not read that DOCX file.") from exc
    parts = [paragraph.text for paragraph in document.paragraphs]
    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                parts.append(" | ".join(dict.fromkeys(cells)))
    return "\n".join(parts)


def _pdf_text(data: bytes) -> str:
    try:
        reader = PdfReader(io.BytesIO(data))
    except PdfReadError as exc:
        raise ValueError("Could not read that PDF.") from exc
    if reader.is_encrypted:
        raise ValueError("That PDF is encrypted. Export an unlocked copy and upload it again.")
    return "\n".join((page.extract_text() or "") for page in reader.pages)
