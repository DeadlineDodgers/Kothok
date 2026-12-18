"""Upload validation: file type, size, and safe object key (FR-2.04, NFR-S-07).

The client's Content-Type header is ignored: only the file's real bytes decide
whether it is allowed.
"""

from __future__ import annotations

import codecs
import re
import zipfile
from dataclasses import dataclass
from enum import StrEnum
from io import BytesIO

from app.core.errors import AppError

MAX_UPLOAD_BYTES = 20 * 1024 * 1024
"""Maximum accepted upload size: 20 MB (FR-2.04)."""

READ_CHUNK_BYTES = 1024 * 1024
"""Read size while checking and storing an upload."""

ZIP_HEADER = b"PK\x03\x04"
PDF_HEADER = b"%PDF"

_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]")
_UNSAFE_CHARS = re.compile(r"[^A-Za-z0-9._-]+")


class UploadError(AppError):
    """Raised when an uploaded file is rejected."""

    status_code = 400
    code = "invalid_file"


class FileTooLargeError(AppError):
    """Raised when an uploaded file is larger than the allowed maximum."""

    status_code = 413
    code = "file_too_large"


class FileKind(StrEnum):
    """Supported upload kinds."""

    PDF = "pdf"
    DOCX = "docx"
    TEXT = "txt"
    MARKDOWN = "md"
    CSV = "csv"


EXTENSION_KINDS: dict[str, FileKind] = {
    ".pdf": FileKind.PDF,
    ".docx": FileKind.DOCX,
    ".txt": FileKind.TEXT,
    ".md": FileKind.MARKDOWN,
    ".markdown": FileKind.MARKDOWN,
    ".csv": FileKind.CSV,
}


@dataclass(frozen=True, slots=True)
class ValidatedUpload:
    """An upload that passed the type and size checks."""

    data: bytes
    filename: str
    kind: FileKind


def safe_filename(filename: str | None) -> str:
    """Return a file name that is safe to use inside an S3 key."""
    name = (filename or "").strip()
    name = name.replace("\\", "/").rsplit("/", maxsplit=1)[-1]
    name = _CONTROL_CHARS.sub("", name)
    name = name.lstrip(".") or "upload"
    name = _UNSAFE_CHARS.sub("_", name)
    if len(name) > 120:
        name = name[-120:]
    return name or "upload"


def build_object_key(workspace_id: object, source_id: object, filename: str) -> str:
    """Return the S3 key for an uploaded file (ADR-0017)."""
    return f"{workspace_id}/sources/{source_id}/{filename}"


def _is_pdf(data: bytes) -> bool:
    return data.startswith(PDF_HEADER)


def _is_docx(data: bytes) -> bool:
    """A DOCX is a zip archive that contains `word/document.xml`."""
    if not data.startswith(ZIP_HEADER):
        return False
    try:
        with zipfile.ZipFile(BytesIO(data)) as archive:
            return "word/document.xml" in archive.namelist()
    except zipfile.BadZipFile:
        return False


def _is_utf8(data: bytes) -> bool:
    """Decode the whole file as UTF-8 using an incremental decoder."""
    decoder = codecs.getincrementaldecoder("utf-8")()
    try:
        decoder.decode(data, final=True)
    except UnicodeDecodeError:
        return False
    return True


def detect_kind(filename: str, data: bytes) -> FileKind | None:
    """Return the file kind when the content matches the extension, else None."""
    suffix = "." + filename.rsplit(".", maxsplit=1)[-1].lower() if "." in filename else ""
    kind = EXTENSION_KINDS.get(suffix)
    if kind is None:
        return None

    if kind is FileKind.PDF:
        return kind if _is_pdf(data) else None
    if kind is FileKind.DOCX:
        return kind if _is_docx(data) else None
    return kind if _is_utf8(data) else None


def validate_upload(filename: str | None, data: bytes) -> ValidatedUpload:
    """Check size, extension, and content, returning the accepted upload."""
    if len(data) > MAX_UPLOAD_BYTES:
        raise FileTooLargeError("File is larger than 20 MB")

    safe_name = safe_filename(filename)
    suffix = "." + safe_name.rsplit(".", maxsplit=1)[-1].lower() if "." in safe_name else ""
    expected = EXTENSION_KINDS.get(suffix)
    if expected is None:
        raise UploadError(
            "Unsupported file type. Allowed: PDF, DOCX, TXT, Markdown, CSV",
            details={"allowed": [".pdf", ".docx", ".txt", ".md", ".markdown", ".csv"]},
        )

    kind = detect_kind(safe_name, data)
    if kind is None:
        if expected in (FileKind.TEXT, FileKind.MARKDOWN, FileKind.CSV):
            raise UploadError(
                "File must be UTF-8 (in Excel: Save As → CSV UTF-8)",
                details={"filename": safe_name},
            )
        raise UploadError(
            "File content does not match its file type",
            details={"filename": safe_name},
        )

    return ValidatedUpload(data=data, filename=safe_name, kind=kind)
