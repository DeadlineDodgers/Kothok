"""Islamic knowledge site vertical pack (VR-I-01..VR-I-03); VR-I-03 is the approval flag."""

from app.verticals.base import COMMON_HANDOFF_TRIGGERS, VerticalPack

ISLAMIC_PACK = VerticalPack(
    vertical="islamic",
    requires_reviewer_approval=True,
    restricted_topics=(
        "new_religious_ruling_fatwa",
        "personal_fiqh_ruling_without_source",
        "unreferenced_religious_claim",
    ),
    handoff_triggers=(
        "personal_religious_question_not_in_sources",
        "fatwa_request",
        "customer_requests_scholar",
        *COMMON_HANDOFF_TRIGGERS,
    ),
    rules=(
        "Answer only from the site's approved content and include Surah:Ayah "
        "or hadith references when provided (VR-I-01).",
        "Never issue a new religious ruling; refer uncovered questions to a "
        "qualified scholar (VR-I-02).",
    ),
    default_tone="formal",
    default_voice="bn-BD-default",
    default_greeting_en=(
        "Assalamu Alaikum! I am an AI virtual assistant. I answer questions "
        "strictly from this site's published scholarly content."
    ),
    default_greeting_bn=(
        "আসসালামু আলাইকুম! আমি একটি এআই ভার্চুয়াল অ্যাসিস্ট্যান্ট। "
        "আমি কেবল এই সাইটের অনুমোদিত ও সূত্রযুক্ত বিষয়বস্তু থেকে উত্তর দিই।"
    ),
    scenario_templates=(
        "referenced_quran_hadith_answer",
        "new_fatwa_refusal_and_scholar_referral",
        "arabic_vocabulary_pronunciation",
    ),
)
