"""Bank & MFS vertical pack (VR-B-01..VR-B-04)."""

from app.verticals.base import VerticalPack

BANK_PACK = VerticalPack(
    vertical="bank",
    requires_reviewer_approval=True,
    restricted_topics=(
        "personal_account_data",
        "customer_balance_or_transactions",
        "investment_or_financial_advice",
        "pin_otp_or_credentials",
    ),
    handoff_triggers=(
        "lost_or_stolen_card",
        "suspected_fraud",
        "customer_complaint",
        "customer_requests_human",
    ),
    rules=(
        "Never disclose or request personal account information in P1 (VR-B-01).",
        "Immediately hand off lost or stolen card reports and suspected fraud "
        "with the official hotline (VR-B-02).",
        "Never give investment or personal financial advice (VR-B-03).",
        "Require compliance reviewer approval before becoming Ready or Live (VR-B-04).",
    ),
    default_tone="formal",
    default_voice="bn-BD-default",
    default_greeting_en=(
        "Hello! I am an AI virtual assistant. I can share general product, "
        "charge, and branch information."
    ),
    default_greeting_bn=(
        "আসসালামু আলাইকুম! আমি একটি এআই ভার্চুয়াল অ্যাসিস্ট্যান্ট। "
        "অ্যাকাউন্ট, কার্ড, চার্জ ও শাখা সংক্রান্ত সাধারণ তথ্যে আপনাকে সাহায্য করতে পারি।"
    ),
    scenario_templates=(
        "general_card_charges",
        "personal_balance_refusal",
        "lost_card_immediate_handoff",
        "investment_advice_refusal",
    ),
)
