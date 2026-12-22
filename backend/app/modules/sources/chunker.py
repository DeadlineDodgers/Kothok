"""Structure-aware chunker for Bangla, English, mixed text, lists, and CSV/tables (FR-2.10)."""

from __future__ import annotations

import csv
import io
import re
import unicodedata
from dataclasses import dataclass

MAX_CHUNK_CHARS = 1200
"""Target maximum characters per knowledge chunk."""

MIN_CHUNK_CHARS = 80
"""Merge tiny blocks (such as a lone heading or short line) into the following chunk."""

MAX_CHUNKS_PER_SOURCE = 20_000
"""Safety cap on chunks per source to prevent runaway ingestion."""

_MD_HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
_LIST_ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
_SENTENCE_BREAK = re.compile(r"(?<=[।.?!])\s+")
_SIMPLE_HEADING_LEVEL = 7
"""Plain-text title lines nest under Markdown headings (levels 1-6) instead of replacing them."""


@dataclass(frozen=True, slots=True)
class ChunkDraft:
    """One chunk ready to persist as a pending knowledge_chunk row."""

    content: str
    heading_path: str | None


def _is_simple_heading(line: str) -> bool:
    """Detect non-Markdown title lines while avoiding normal short sentences."""
    s = line.strip()
    if not s or len(s) > 70 or len(s.split()) > 8:
        return False
    if s.endswith(("।", ".", "?", "!", ",", ";", ":")):
        return False
    if _LIST_ITEM.match(s):
        return False
    # All-caps short title (ASCII) or Title Case without lowercase connectors
    if s.isascii() and s.isupper() and any(ch.isalpha() for ch in s):
        return True
    words = s.split()
    return s.isascii() and len(words) <= 6 and all(w[0].isupper() for w in words if w[0].isalpha())


_NON_BREAKING_ABBREVS = re.compile(
    r"(?:^|\s)(?:Tk|Dr|Mr|Mrs|Ms|No|Rs|St|vs|etc|e\.g|i\.e)\.$",
    re.I,
)


def _split_sentences(text: str) -> list[str]:
    """Split on । . ? ! followed by whitespace/newline, never inside numbers or 'Tk. 60'."""
    raw_parts = _SENTENCE_BREAK.split(text.strip())
    sentences: list[str] = []
    for part in raw_parts:
        clean = part.strip()
        if not clean:
            continue
        if sentences and _NON_BREAKING_ABBREVS.search(sentences[-1]):
            sentences[-1] = f"{sentences[-1]} {clean}"
        else:
            sentences.append(clean)
    return sentences


def _split_long_text(text: str, max_chars: int) -> list[str]:
    """Split a long block along sentence boundaries, falling back to word boundaries."""
    if len(text) <= max_chars:
        return [text]

    sentences = _split_sentences(text)
    if len(sentences) <= 1:
        # Word-level fallback when a single sentence exceeds max_chars
        words = text.split()
        out: list[str] = []
        buf = ""
        for w in words:
            candidate = f"{buf} {w}".strip() if buf else w
            if len(candidate) > max_chars and buf:
                out.append(buf)
                buf = w
            else:
                buf = candidate
        if buf:
            out.append(buf)
        return out

    chunks: list[str] = []
    current = ""
    for sent in sentences:
        if len(sent) > max_chars:
            if current:
                chunks.append(current)
                current = ""
            chunks.extend(_split_long_text(sent, max_chars))
            continue
        candidate = f"{current} {sent}".strip() if current else sent
        if len(candidate) > max_chars:
            chunks.append(current)
            current = sent
        else:
            current = candidate
    if current:
        chunks.append(current)
    return chunks


def _parse_csv_chunks(text: str, max_chars: int) -> list[ChunkDraft]:
    """Format CSV rows with column headers on every row and pack up to max_chars."""
    reader = list(csv.reader(io.StringIO(text)))
    if len(reader) < 2:
        return []
    headers = [h.strip() for h in reader[0]]
    if not any(headers):
        return []

    formatted_rows: list[str] = []
    for row in reader[1:]:
        if not any(cell.strip() for cell in row):
            continue
        pairs = [
            f"{headers[i]}: {row[i].strip()}"
            for i in range(min(len(headers), len(row)))
            if headers[i] and row[i].strip()
        ]
        if pairs:
            formatted_rows.append(", ".join(pairs))

    if not formatted_rows:
        return []

    chunks: list[ChunkDraft] = []
    buf = ""
    for r in formatted_rows:
        candidate = f"{buf}\n{r}" if buf else r
        if len(candidate) > max_chars and buf:
            chunks.append(ChunkDraft(content=buf, heading_path=None))
            buf = r
        else:
            buf = candidate
    if buf:
        chunks.append(ChunkDraft(content=buf, heading_path=None))
    return chunks


def _parse_markdown_table(lines: list[str]) -> list[str]:
    """Turn a Markdown pipe table into header-prefixed lines."""
    rows: list[list[str]] = []
    for line in lines:
        stripped = line.strip().strip("|")
        cells = [c.strip() for c in stripped.split("|")]
        if all(re.fullmatch(r":?-{2,}:?", c) or not c for c in cells):
            continue
        rows.append(cells)
    if len(rows) < 2:
        return ["\n".join(lines)]
    headers = rows[0]
    out: list[str] = []
    for row in rows[1:]:
        pairs = [
            f"{headers[i]}: {row[i]}"
            for i in range(min(len(headers), len(row)))
            if headers[i] and row[i]
        ]
        if pairs:
            out.append(", ".join(pairs))
    return out or ["\n".join(lines)]


def _with_doc_title(draft: ChunkDraft, title: str) -> ChunkDraft:
    """Put the title first in the text and the heading path, unless it is already there."""
    key = title.casefold()
    content, path = draft.content, draft.heading_path
    if content.split("\n", 1)[0].strip().casefold() != key:
        content = f"{title}\n{content}"
    if path is None:
        path = title
    elif path.casefold() != key and not path.casefold().startswith(f"{key} > "):
        path = f"{title} > {path}"
    return ChunkDraft(content=content, heading_path=path)


def chunk_text(
    raw_text: str,
    *,
    is_csv: bool = False,
    max_chars: int = MAX_CHUNK_CHARS,
    doc_title: str | None = None,
) -> list[ChunkDraft]:
    """Split NFC-normalized text into structure-aware chunks keeping heading_path.

    `doc_title` is repeated in every chunk, for texts whose title is not in the text itself.
    """
    text = unicodedata.normalize("NFC", raw_text).strip()
    if not text:
        return []

    if is_csv:
        csv_chunks = _parse_csv_chunks(text, max_chars)
        if csv_chunks:
            return csv_chunks

    lines = text.splitlines()
    heading_stack: list[tuple[int, str]] = []
    blocks: list[tuple[str | None, str]] = []
    para_lines: list[str] = []
    list_lines: list[str] = []
    table_lines: list[str] = []

    heading_has_body = True

    def current_heading() -> str | None:
        return " > ".join(title for _, title in heading_stack) or None

    def push_heading(level: int, title: str) -> None:
        nonlocal heading_stack, heading_has_body
        if not heading_has_body and heading_stack and level <= heading_stack[-1][0]:
            # A heading with no text and no sub-heading is kept, so its words stay searchable.
            parent = " > ".join(t for _, t in heading_stack[:-1]) or None
            blocks.append((parent, heading_stack[-1][1]))
        heading_stack = [(lv, t) for lv, t in heading_stack if lv < level]
        heading_stack.append((level, title))
        heading_has_body = False

    def add_block(body: str) -> None:
        nonlocal heading_has_body
        blocks.append((current_heading(), body))
        heading_has_body = True

    def flush_para() -> None:
        if para_lines:
            add_block("\n".join(para_lines).strip())
            para_lines.clear()

    def flush_list() -> None:
        if list_lines:
            add_block("\n".join(list_lines).strip())
            list_lines.clear()

    def flush_table() -> None:
        if table_lines:
            for row_text in _parse_markdown_table(table_lines):
                add_block(row_text)
            table_lines.clear()

    for line in lines:
        stripped = line.strip()
        if not stripped:
            flush_para()
            flush_list()
            flush_table()
            continue

        md_match = _MD_HEADING.match(stripped)
        if md_match:
            flush_para()
            flush_list()
            flush_table()
            push_heading(len(md_match.group(1)), md_match.group(2).strip())
            continue

        if "|" in stripped and stripped.startswith("|"):
            flush_para()
            flush_list()
            table_lines.append(stripped)
            continue
        flush_table()

        if _LIST_ITEM.match(line):
            flush_para()
            list_lines.append(stripped)
            continue
        flush_list()

        if not para_lines and _is_simple_heading(stripped):
            push_heading(_SIMPLE_HEADING_LEVEL, stripped)
            continue

        para_lines.append(stripped)

    flush_para()
    flush_list()
    flush_table()
    if not heading_has_body and heading_stack:
        blocks.append((" > ".join(t for _, t in heading_stack[:-1]) or None, heading_stack[-1][1]))

    # Merge tiny blocks into the next block of the SAME section, then split long blocks
    merged: list[tuple[str | None, str]] = []
    carry_text = ""
    carry_heading: str | None = None
    for heading, body in blocks:
        if carry_text:
            combined = f"{carry_text}\n{body}"
            if heading == carry_heading and len(combined) <= max_chars:
                body = combined
            else:
                merged.append((carry_heading, carry_text))
            carry_text = ""
            carry_heading = None

        if len(body) < MIN_CHUNK_CHARS:
            carry_text = body
            carry_heading = heading
        else:
            merged.append((heading, body))

    if carry_text:
        if (
            merged
            and merged[-1][0] == carry_heading
            and len(merged[-1][1]) + len(carry_text) + 1 <= max_chars
        ):
            merged[-1] = (carry_heading, f"{merged[-1][1]}\n{carry_text}")
        else:
            merged.append((carry_heading, carry_text))

    top = " ".join(unicodedata.normalize("NFC", doc_title or "").split())
    result: list[ChunkDraft] = []
    for heading, body in merged:
        # Repeat the nearest heading in the text so keyword search can find it.
        title = heading.rsplit(" > ", 1)[-1] if heading else ""
        if title and body.startswith(title):
            title = ""
        budget = max_chars - (len(title) + 1 if title else 0) - (len(top) + 1 if top else 0)
        for part in _split_long_text(body, budget):
            content = f"{title}\n{part}" if title else part
            draft = ChunkDraft(content=content, heading_path=heading)
            result.append(_with_doc_title(draft, top) if top else draft)
    return result
