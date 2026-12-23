"""Fixed example data for the F3 contract; made-up shop, same for every workspace."""

# TODO(#91): delete this file when F3-2 to F3-6 return real data.

import uuid

from app.modules.facts.schemas import (
    FactRead,
    FactSource,
    HeldBackPart,
    MissingFactRead,
    ReleasePreview,
    ReleaseWarning,
    SourceTextPage,
    SourceTextRead,
    TextPart,
)


def _id(number: int) -> uuid.UUID:
    return uuid.UUID(f"00000000-0000-7000-8000-{number:012d}")


PDF_ID, WEBSITE_ID = _id(1), _id(2)
FACT_60_ID, FACT_80_ID, FACT_HOURS_ID = _id(11), _id(12), _id(13)
PDF_TITLE, WEBSITE_TITLE = "Delivery policy.pdf", "Shop website"
PDF_TEXT = "ঢাকার ভিতরে ডেলিভারি চার্জ ৬০ টাকা।"
WEBSITE_TEXT = "Delivery inside Dhaka costs 80 BDT."
HOURS_TEXT = "The shop is open from 10 AM to 8 PM."
STOCK_TEXT = "We have 80 pieces in stock."

FACTS = (
    FactRead(
        id=FACT_60_ID,
        kind="charge",
        fact_key="delivery_charge.inside_dhaka",
        name="Delivery charge inside Dhaka",
        value="60 BDT",
        name_bn="ঢাকার ভিতরে ডেলিভারি চার্জ",
        value_bn="৬০ টাকা",
        price_bdt=60,
        review_status="pending",
        in_use=False,
        conflicts_with=[FACT_80_ID],
        sources=[FactSource(source_id=PDF_ID, title=PDF_TITLE, snippet=PDF_TEXT)],
    ),
    FactRead(
        id=FACT_80_ID,
        kind="charge",
        fact_key="delivery_charge.inside_dhaka",
        name="Delivery charge inside Dhaka",
        value="80 BDT",
        price_bdt=80,
        review_status="pending",
        in_use=False,
        conflicts_with=[FACT_60_ID],
        sources=[FactSource(source_id=WEBSITE_ID, title=WEBSITE_TITLE, snippet=WEBSITE_TEXT)],
    ),
    FactRead(
        id=FACT_HOURS_ID,
        kind="hours",
        fact_key="opening_hours",
        name="Opening hours",
        value="10 AM to 8 PM",
        review_status="approved",
        in_use=True,
        sources=[FactSource(source_id=WEBSITE_ID, title=WEBSITE_TITLE, snippet=HOURS_TEXT)],
    ),
)

MISSING_FACTS = (
    MissingFactRead(
        fact_key="return_policy", kind="policy", name="Return policy", name_bn="পণ্য ফেরতের নিয়ম"
    ),
)

HELD_BACK = (
    HeldBackPart(
        chunk_id=_id(21),
        source_id=PDF_ID,
        source_title=PDF_TITLE,
        text=PDF_TEXT,
        reasons=["open_conflict"],
    ),
    HeldBackPart(
        chunk_id=_id(22),
        source_id=WEBSITE_ID,
        source_title=WEBSITE_TITLE,
        text=WEBSITE_TEXT,
        reasons=["open_conflict"],
    ),
)

SOURCE_TEXTS = (
    SourceTextRead(
        source_id=PDF_ID,
        title=PDF_TITLE,
        review_status="pending",
        in_use=False,
        facts_status="done",
        pages=[SourceTextPage(id=_id(31), title="Page 1", text=PDF_TEXT)],
        held_back=[HELD_BACK[0]],
        not_checked=[],
    ),
    SourceTextRead(
        source_id=WEBSITE_ID,
        title=WEBSITE_TITLE,
        review_status="approved",
        in_use=True,
        facts_status="partial",
        pages=[
            SourceTextPage(
                id=_id(32), title="Home", text=f"{WEBSITE_TEXT}\n{HOURS_TEXT}\n{STOCK_TEXT}"
            )
        ],
        held_back=[HELD_BACK[1]],
        not_checked=[
            TextPart(
                chunk_id=_id(23),
                source_id=WEBSITE_ID,
                source_title=WEBSITE_TITLE,
                text=STOCK_TEXT,
            )
        ],
    ),
)

RELEASE_PREVIEW = ReleasePreview(
    current_number=1,
    next_number=2,
    facts_added=1,
    facts_removed=0,
    text_parts_added=1,
    text_parts_removed=1,
    pending_facts=2,
    held_back=list(HELD_BACK),
    warnings=[
        ReleaseWarning(
            chunk_id=_id(23),
            source_id=WEBSITE_ID,
            source_title=WEBSITE_TITLE,
            text=STOCK_TEXT,
            fact_id=FACT_80_ID,
            number="80",
        )
    ],
    newer_draft_exists=False,
)
