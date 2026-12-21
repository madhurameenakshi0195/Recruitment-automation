"""Resume file handling: validation and text extraction (PDF / DOCX)."""

import re
import uuid
from pathlib import Path

from docx import Document
from pypdf import PdfReader


class ResumeError(Exception):
    pass


MAGIC = {
    "pdf": b"%PDF",
    "docx": b"PK\x03\x04",  # DOCX is a zip container
}


def extension_of(filename):
    return Path(filename or "").suffix.lower().lstrip(".")


def validate_upload(filename, head_bytes, allowed):
    """Check extension AND file signature so a renamed file is rejected."""
    ext = extension_of(filename)
    if ext not in allowed:
        raise ResumeError("Only PDF and DOCX resumes are supported")
    if not head_bytes.startswith(MAGIC[ext]):
        raise ResumeError("File content does not match its extension")
    return ext


def new_stored_name(ext):
    return f"{uuid.uuid4().hex}.{ext}"


def extract_text(path, file_type):
    path = Path(path)
    if file_type == "pdf":
        try:
            reader = PdfReader(str(path))
            text = "\n".join((p.extract_text() or "") for p in reader.pages)
        except Exception as exc:
            raise ResumeError(f"Could not read PDF: {exc}")
    elif file_type == "docx":
        try:
            doc = Document(str(path))
        except Exception as exc:
            raise ResumeError(f"Could not read DOCX: {exc}")
        parts = [p.text for p in doc.paragraphs]
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    parts.append(cell.text)
        text = "\n".join(parts)
    else:
        raise ResumeError("Unsupported file type")

    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if not text:
        raise ResumeError(
            "No text could be extracted (scanned PDF?). Upload a text-based PDF or DOCX."
        )
    return text
