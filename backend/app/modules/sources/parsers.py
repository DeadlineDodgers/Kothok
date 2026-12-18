"""File parsers (PDF, DOCX, UTF-8 text) and legacy Bangla font detection (FR-2.05, NFR-L-02)."""

from __future__ import annotations

import unicodedata
import zipfile
from collections.abc import Sequence
from dataclasses import dataclass
from io import BytesIO
from typing import Any

from docx import Document
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.modules.sources.upload import FileKind

MAX_EXTRACTED_CHARS = 5_000_000
"""Stop parsing if total extracted text exceeds 5 million characters."""

MAX_DOCX_UNCOMPRESSED_BYTES = 100 * 1024 * 1024
"""Reject DOCX archives whose uncompressed contents exceed 100 MB (zip-bomb guard)."""

NO_TEXT_ERROR = "No text found. Is this a scanned PDF?"
"""Error reason when a file yields no readable text."""

_BIJOY_MARKERS = frozenset("©¨†‡Š‰‹›œšž¢£¤¥¦§ª«¬®¯°±²³´µ¶·¸¹º»¼½¾¿ÀÁÂÃÄÅÆÇÈÉÊËÌÍÎÏÐÑÒÓÔÕÖ×ØÙÚÛÜÝÞß")


class PermanentParseError(Exception):
    """Raised on unrecoverable file errors (corrupt, encrypted, empty, or over limit)."""


@dataclass(frozen=True, slots=True)
class ParsedPage:
    """One extracted, NFC-normalized page of text."""

    text: str
    is_legacy_bangla: bool


def normalize_nfc(text: str) -> str:
    """Return NFC-normalized Unicode text (NFR-L-02)."""
    return unicodedata.normalize("NFC", text)


def _strip_pdf_subset_prefix(font_name: str) -> str:
    """Strip PDF subset tag like 'ABCDEF+SutonnyMJ' -> 'SutonnyMJ'."""
    if "+" in font_name:
        prefix, rest = font_name.split("+", 1)
        if len(prefix) == 6 and prefix.isalpha() and prefix.isupper():
            return rest
    return font_name


def _is_bijoy_font(font_name: str) -> bool:
    clean = _strip_pdf_subset_prefix(font_name).lstrip("/").strip()
    lower = clean.lower()
    return "sutonny" in lower or lower.endswith("mj")


def _has_unicode_bangla(stripped: str) -> bool:
    bangla_count = sum(1 for ch in stripped if "\u0980" <= ch <= "\u09ff")
    return bangla_count >= 5 or bangla_count / len(stripped) >= 0.02


def detect_legacy_bangla(text: str, fonts: Sequence[str] = ()) -> bool:
    """Detect legacy non-Unicode Bangla (Bijoy/SutonnyMJ) text.

    Real Bangla Unicode letters (U+0980-U+09FF) always mean Unicode, whatever the
    font is called (SutonnyOMJ is a Unicode font). Otherwise a Bijoy font name
    ("SutonnyMJ", "...MJ") flags it, and as a backup a high density of Bijoy
    marker characters does.
    """
    stripped = "".join(ch for ch in text if not ch.isspace())
    if not stripped or _has_unicode_bangla(stripped):
        return False

    if any(_is_bijoy_font(f) for f in fonts if f):
        return True

    if len(stripped) < 20:
        return False
    bijoy_chars = sum(1 for ch in stripped if ch in _BIJOY_MARKERS)
    return bijoy_chars >= 3 and bijoy_chars / len(stripped) >= 0.04


def _extract_pdf_page_fonts(page: Any) -> list[str]:
    fonts: list[str] = []
    try:
        resources = page.get("/Resources")
        if resources is None:
            return fonts
        font_dict = resources.get("/Font")
        if font_dict is None:
            return fonts
        resolved = font_dict.get_object() if hasattr(font_dict, "get_object") else font_dict
        for val in resolved.values():
            obj = val.get_object() if hasattr(val, "get_object") else val
            base_font = obj.get("/BaseFont") if hasattr(obj, "get") else None
            if base_font is not None:
                fonts.append(str(base_font))
    except Exception:  # noqa: BLE001 - font metadata is best-effort
        return fonts
    return fonts


def _parse_pdf(data: bytes) -> list[ParsedPage]:
    try:
        reader = PdfReader(BytesIO(data))
    except PdfReadError as exc:
        raise PermanentParseError("Could not read PDF file") from exc
    except Exception as exc:  # noqa: BLE001
        raise PermanentParseError("Could not read PDF file") from exc

    if reader.is_encrypted:
        raise PermanentParseError("PDF is password-protected")

    pages: list[ParsedPage] = []
    total_chars = 0
    for page in reader.pages:
        try:
            raw = page.extract_text() or ""
        except Exception as exc:  # noqa: BLE001
            raise PermanentParseError("Could not extract text from PDF") from exc
        text = normalize_nfc(raw).strip()
        if not text:
            continue
        total_chars += len(text)
        if total_chars > MAX_EXTRACTED_CHARS:
            raise PermanentParseError("File exceeds 5 million character limit")
        fonts = _extract_pdf_page_fonts(page)
        pages.append(ParsedPage(text=text, is_legacy_bangla=detect_legacy_bangla(text, fonts)))
    return pages


def _docx_style_fonts(doc: Any) -> list[str]:
    """Font names set on styles (Bijoy documents often set the font on Normal, not on runs)."""
    fonts: list[str] = []
    try:
        for style in doc.styles:
            font = getattr(style, "font", None)
            name = getattr(font, "name", None) if font is not None else None
            if name:
                fonts.append(str(name))
    except Exception:  # noqa: BLE001 - font metadata is best-effort
        return fonts
    return fonts


def _parse_docx(data: bytes) -> list[ParsedPage]:
    try:
        with zipfile.ZipFile(BytesIO(data)) as archive:
            total_uncompressed = sum(info.file_size for info in archive.infolist())
    except zipfile.BadZipFile as exc:
        raise PermanentParseError("Could not read DOCX file") from exc

    if total_uncompressed > MAX_DOCX_UNCOMPRESSED_BYTES:
        raise PermanentParseError("DOCX uncompressed size exceeds 100 MB limit")

    try:
        doc = Document(BytesIO(data))
    except Exception as exc:  # noqa: BLE001
        raise PermanentParseError("Could not read DOCX file") from exc

    parts: list[str] = []
    fonts: list[str] = _docx_style_fonts(doc)
    total_chars = 0

    for para in doc.paragraphs:
        if para.text.strip():
            parts.append(para.text)
            total_chars += len(para.text)
            if total_chars > MAX_EXTRACTED_CHARS:
                raise PermanentParseError("File exceeds 5 million character limit")
        for run in para.runs:
            if run.font.name:
                fonts.append(run.font.name)

    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                if cell.text.strip():
                    parts.append(cell.text)
                    total_chars += len(cell.text)
                    if total_chars > MAX_EXTRACTED_CHARS:
                        raise PermanentParseError("File exceeds 5 million character limit")

    combined = normalize_nfc("\n".join(parts)).strip()
    if not combined:
        return []
    return [ParsedPage(text=combined, is_legacy_bangla=detect_legacy_bangla(combined, fonts))]


def _parse_text(data: bytes) -> list[ParsedPage]:
    try:
        decoded = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise PermanentParseError("File is not valid UTF-8") from exc

    if len(decoded) > MAX_EXTRACTED_CHARS:
        raise PermanentParseError("File exceeds 5 million character limit")
    text = normalize_nfc(decoded).strip()
    if not text:
        return []
    return [ParsedPage(text=text, is_legacy_bangla=detect_legacy_bangla(text))]


def parse_file(kind: FileKind, data: bytes) -> list[ParsedPage]:
    """Parse an uploaded file into NFC-normalized pages; raise PermanentParseError on failure."""
    if kind is FileKind.PDF:
        pages = _parse_pdf(data)
    elif kind is FileKind.DOCX:
        pages = _parse_docx(data)
    else:
        pages = _parse_text(data)

    if not pages:
        raise PermanentParseError(NO_TEXT_ERROR)
    return pages
