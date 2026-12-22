"""Unit tests for the structure-aware chunker (F2-5, FR-2.10)."""

from __future__ import annotations

from app.modules.sources.chunker import MAX_CHUNK_CHARS, chunk_text


def test_chunker_headings_and_mixed_bangla_english() -> None:
    """Tracks heading_path, keeps NFC Bangla, and avoids treating short sentences as headings."""
    doc = (
        "# Shop Policies\n"
        "## Shipping\n"
        "We deliver all over Dhaka within 24 to 48 hours and outside Dhaka within 3 days.\n\n"
        "আমাদের ডেলিভারি চার্জ Tk. 60 এবং সময় ১.৫ দিন লাগে। আপনি ক্যাশ অন ডেলিভারি করতে পারবেন।\n\n"
        "- Free return within 7 days\n"
        "- Unopened packaging required\n"
    )
    chunks = chunk_text(doc)
    assert len(chunks) >= 2
    assert all(c.heading_path == "Shop Policies > Shipping" for c in chunks)
    joined = "\n".join(c.content for c in chunks)
    assert "We deliver all over Dhaka within 24 to 48 hours" in joined
    assert "Tk. 60" in joined
    assert "১.৫" in joined


def test_chunker_normal_short_sentences_are_not_headings() -> None:
    """Normal short sentences with punctuation are not promoted to heading_path."""
    text = "Delivery takes two days.\n\nReturns are free."
    chunks = chunk_text(text)
    assert len(chunks) == 1
    assert chunks[0].heading_path is None
    assert "Delivery takes two days." in chunks[0].content
    assert "Returns are free." in chunks[0].content


def test_chunker_csv_keeps_column_headers_on_every_row() -> None:
    """Every CSV chunk preserves the column headers on each row."""
    csv_data = (
        "PRODUCT,PRICE,STOCK\nCOTTON TSHIRT,450,YES\nLINEN PANJABI,1450,NO\nDENIM JACKET,2200,YES\n"
    )
    chunks = chunk_text(csv_data, is_csv=True, max_chars=70)
    assert len(chunks) >= 2
    assert "PRODUCT: COTTON TSHIRT, PRICE: 450, STOCK: YES" in chunks[0].content
    for chunk in chunks:
        assert "PRODUCT:" in chunk.content
        assert "PRICE:" in chunk.content
        assert "STOCK:" in chunk.content


def test_chunker_never_splits_inside_numbers_or_tk_and_respects_bangla_dari() -> None:
    """Long sections split at '।' or '.' + space, never inside 'Tk. 60' or '১.৫'."""
    s1 = "আমাদের পণ্যের দাম Tk. 60 এবং ওজন ১.৫ কেজি।"
    s2 = "ঢাকার ভেতরে ২৪ ঘণ্টায় ডেলিভারি দেওয়া হয়।"
    s3 = "ঢাকার বাইরে ৩ দিনের মধ্যে কুরিয়ারের মাধ্যমে পৌঁছানো হয়।"
    long_text = f"{s1} {s2} {s3}"

    chunks = chunk_text(long_text, max_chars=75)
    assert len(chunks) >= 2
    for c in chunks:
        assert len(c.content) <= 75
    joined = " ".join(c.content for c in chunks)
    assert "Tk. 60" in joined
    assert "১.৫" in joined


def test_chunker_merges_tiny_pieces_and_normalizes_nfc() -> None:
    """Tiny lines merge into the following chunk and NFD text becomes NFC."""
    decomposed = "ক\u09beজ"
    text = f"Note:\n\n{decomposed} সম্পর্কে বিস্তারিত তথ্য এখানে দেওয়া হলো যা যথেষ্ট বড় একটি অনুচ্ছেদ।"
    chunks = chunk_text(text)
    assert len(chunks) == 1
    assert "কাজ" in chunks[0].content
    assert "Note:" in chunks[0].content
    assert len(chunks[0].content) <= MAX_CHUNK_CHARS


def test_chunker_never_moves_a_short_section_under_the_next_heading() -> None:
    """A tiny section stays under its own heading instead of merging into the next one."""
    doc = (
        "## Delivery\nDelivery is free in Dhaka.\n\n"
        "## Returns\nYou can return any product within 7 days if it is unused and in the "
        "original box with the receipt."
    )
    chunks = chunk_text(doc)
    delivery = [c for c in chunks if "free in Dhaka" in c.content]
    returns = [c for c in chunks if "return any product" in c.content]
    assert len(delivery) == 1
    assert delivery[0].heading_path == "Delivery"
    assert "return any product" not in delivery[0].content
    assert returns[0].heading_path == "Returns"


def test_chunker_keeps_heading_words_searchable_and_nests_plain_titles() -> None:
    """Heading text is repeated in content, and a plain title keeps its Markdown parent."""
    doc = (
        "# Our Shop\n"
        "Cash On Delivery Available\n"
        "We deliver all over Bangladesh within 3 days and you pay when you get the parcel."
    )
    chunks = chunk_text(doc)
    assert len(chunks) == 1
    assert chunks[0].heading_path == "Our Shop > Cash On Delivery Available"
    assert chunks[0].content.startswith("Cash On Delivery Available\n")
    assert "We deliver all over Bangladesh" in chunks[0].content


def test_chunker_keeps_a_heading_that_has_no_text_under_it() -> None:
    """A heading with no body is still saved, so its words are not lost."""
    chunks = chunk_text(
        "# Shop\nCash On Delivery Available\n\n## Returns\nNo returns on sale items."
    )
    assert any("Cash On Delivery Available" in c.content for c in chunks)


def test_chunker_puts_the_document_title_in_every_chunk() -> None:
    """A title kept outside the text still reaches every chunk, within the size limit."""
    text = "## Outside Dhaka\n" + "It costs 120 taka and takes 3 days. " * 10
    chunks = chunk_text(text, max_chars=150, doc_title="Delivery charge")
    assert len(chunks) > 1
    for chunk in chunks:
        assert chunk.content.startswith("Delivery charge\nOutside Dhaka\n")
        assert chunk.heading_path == "Delivery charge > Outside Dhaka"
        assert len(chunk.content) <= 150


def test_chunker_does_not_repeat_a_title_that_is_already_in_the_text() -> None:
    """The title is added once, even when the text starts with it."""
    for text in ("# Return Policy\nWithin 7 days.", "return policy\nWithin 7 days."):
        [chunk] = chunk_text(text, doc_title="Return policy")
        assert chunk.content.casefold().count("return policy") == 1
        assert (chunk.heading_path or "").casefold() == "return policy"
