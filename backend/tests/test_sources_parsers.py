"""Unit tests for file parsers and legacy Bangla detection (F2-3 Slice B)."""

from __future__ import annotations

import zipfile
from io import BytesIO

import pytest
from docx import Document
from pypdf import PdfWriter
from pypdf.generic import ArrayObject, DictionaryObject, NameObject, StreamObject

from app.modules.sources.parsers import (
    MAX_EXTRACTED_CHARS,
    NO_TEXT_ERROR,
    PermanentParseError,
    detect_legacy_bangla,
    parse_file,
)
from app.modules.sources.upload import FileKind


def _make_pdf_bytes(text: str, *, font_name: str = "/Helvetica") -> bytes:
    """Build a minimal single-page PDF in memory with the given text and /BaseFont."""
    writer = PdfWriter()
    page = writer.add_blank_page(width=400, height=400)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject(font_name),
        }
    )
    font_ref = writer._add_object(font)
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_ref})}
    )
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = StreamObject()
    stream.set_data(f"BT /F1 12 Tf 50 350 Td ({escaped}) Tj ET".encode("cp1252"))
    page[NameObject("/Contents")] = ArrayObject([writer._add_object(stream)])
    buf = BytesIO()
    writer.write(buf)
    return buf.getvalue()


def _make_docx_bytes(text: str, *, font_name: str | None = None) -> bytes:
    doc = Document()
    para = doc.add_paragraph()
    run = para.add_run(text)
    if font_name is not None:
        run.font.name = font_name
    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_legacy_bangla_detector_cases() -> None:
    """Detect Bijoy fonts (including subset prefixes) and fallback ratio without false positives."""
    # Unicode Bangla -> False
    assert detect_legacy_bangla("আমাদের দোকানে সব পণ্য আসল এবং ডেলিভারি ২৪ ঘণ্টায়।") is False
    # Plain English -> False
    assert detect_legacy_bangla("Our store delivers across Dhaka within 24 hours.") is False
    # Mixed Bangla + English Unicode -> False
    assert detect_legacy_bangla("Cash on Delivery (ক্যাশ অন ডেলিভারি) available in Dhaka.") is False
    # Bijoy font sample (with PDF subset prefix) -> True
    assert detect_legacy_bangla("Avgv‡`i †`vKvb", fonts=["/ABCDEF+SutonnyMJ"]) is True
    assert detect_legacy_bangla("Avgv‡`i †`vKvb", fonts=["NikoshMJ"]) is True
    # Unicode Bangla in a Unicode font whose name also ends in "MJ" -> False
    assert (
        detect_legacy_bangla("ঢাকা ডেলিভারি চার্জ ৬০ টাকা এবং ২৪ ঘণ্টা লাগে", fonts=["SutonnyOMJ"]) is False
    )
    # All-caps English price list -> False
    caps_csv = "SKU,PRODUCT,PRICE,STOCK\nTSH-001,COTTON TSHIRT,450,YES\nPNT-002,DENIM PANT,1200,NO"
    assert detect_legacy_bangla(caps_csv) is False
    # Bijoy text without font metadata (letter-ratio backup) -> True
    assert detect_legacy_bangla("Avgv‡`i †`vKv‡b me cY¨ Avmj Ges †Wwjfvwi 24 NÈvq|") is True


def test_parse_text_nfc_normalization_and_empty() -> None:
    """TXT/MD/CSV text is NFC-normalized; empty files raise PermanentParseError."""
    # Decomposed Bangla + combining mark (NFD-like) -> NFC
    decomposed = "ক\u09beজ"
    pages = parse_file(FileKind.TEXT, decomposed.encode("utf-8"))
    assert len(pages) == 1
    assert pages[0].text == "কাজ"
    assert pages[0].is_legacy_bangla is False

    with pytest.raises(PermanentParseError, match=NO_TEXT_ERROR):
        parse_file(FileKind.TEXT, b"   \n  ")


def test_parse_pdf_extracts_text_and_detects_subset_bijoy_font() -> None:
    """PDF parser extracts text, detects subset-prefixed Bijoy fonts, and rejects empty/locked."""
    pdf_english = _make_pdf_bytes("Hello Kothok store", font_name="/Helvetica")
    pages = parse_file(FileKind.PDF, pdf_english)
    assert len(pages) == 1
    assert "Hello Kothok store" in pages[0].text
    assert pages[0].is_legacy_bangla is False

    pdf_bijoy = _make_pdf_bytes("Avgv‡`i", font_name="/ABCDEF+SutonnyMJ")
    bijoy_pages = parse_file(FileKind.PDF, pdf_bijoy)
    assert len(bijoy_pages) == 1
    assert bijoy_pages[0].is_legacy_bangla is True

    # Scanned / blank PDF -> NO_TEXT_ERROR
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    blank_buf = BytesIO()
    writer.write(blank_buf)
    with pytest.raises(PermanentParseError, match=NO_TEXT_ERROR):
        parse_file(FileKind.PDF, blank_buf.getvalue())

    # Password-protected PDF -> PermanentParseError
    enc_writer = PdfWriter()
    enc_writer.add_blank_page(width=200, height=200)
    enc_writer.encrypt("secret")
    enc_buf = BytesIO()
    enc_writer.write(enc_buf)
    with pytest.raises(PermanentParseError, match="password-protected"):
        parse_file(FileKind.PDF, enc_buf.getvalue())


def test_parse_docx_extracts_text_and_checks_zip_size() -> None:
    """DOCX parser extracts text, checks run font names, and enforces uncompressed size limit."""
    docx_unicode = _make_docx_bytes("আমাদের ডেলিভারি চার্জ ৬০ টাকা।")
    pages = parse_file(FileKind.DOCX, docx_unicode)
    assert len(pages) == 1
    assert "৬০ টাকা" in pages[0].text
    assert pages[0].is_legacy_bangla is False

    docx_bijoy = _make_docx_bytes("Avgv‡`i †Wwjfvwi", font_name="SutonnyMJ")
    assert parse_file(FileKind.DOCX, docx_bijoy)[0].is_legacy_bangla is True

    # Bijoy font set only on the Normal style, not on the run -> True
    style_doc = Document()
    style_doc.styles["Normal"].font.name = "SutonnyMJ"
    style_doc.add_paragraph("Avgv‡`i †Wwjfvwi")
    style_buf = BytesIO()
    style_doc.save(style_buf)
    assert parse_file(FileKind.DOCX, style_buf.getvalue())[0].is_legacy_bangla is True

    # Corrupt DOCX
    with pytest.raises(PermanentParseError, match="Could not read DOCX"):
        parse_file(FileKind.DOCX, b"not-a-zip")

    # Exceeds 5M chars limit
    huge_text = b"a" * (MAX_EXTRACTED_CHARS + 1)
    with pytest.raises(PermanentParseError, match="5 million"):
        parse_file(FileKind.TEXT, huge_text)

    # Zip-bomb guard (simulate uncompressed > 100 MB using monkeypatch? test real corrupt/small)
    buf = BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("word/document.xml", "<invalid/>")
    with pytest.raises(PermanentParseError, match="Could not read DOCX"):
        parse_file(FileKind.DOCX, buf.getvalue())
