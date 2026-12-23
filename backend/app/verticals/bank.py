"""Bank & MFS vertical pack (VR-B-01..VR-B-04); VR-B-04 is the reviewer approval flag."""

from app.verticals.base import COMMON_HANDOFF_TRIGGERS, ExpectedFact, VerticalPack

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
        *COMMON_HANDOFF_TRIGGERS,
    ),
    rules=(
        "Never disclose or request personal account information in P1 (VR-B-01).",
        "Immediately hand off lost or stolen card reports and suspected fraud, and give "
        "the bank's hotline from approved content; never guess a number (VR-B-02).",
        "Never give investment or personal financial advice (VR-B-03).",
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
    expected_facts=(
        ExpectedFact("hotline", "contact", "Hotline", "হটলাইন"),
        ExpectedFact("lost_card_steps", "policy", "What to do if a card is lost", "কার্ড হারালে করণীয়"),
        ExpectedFact("opening_hours", "hours", "Branch opening hours", "শাখা খোলা থাকার সময়"),
        ExpectedFact("head_office_address", "branch", "Head office address", "প্রধান কার্যালয়ের ঠিকানা"),
        ExpectedFact(
            "account_opening_documents",
            "policy",
            "Documents to open an account",
            "অ্যাকাউন্ট খুলতে প্রয়োজনীয় কাগজপত্র",
        ),
        ExpectedFact(
            "debit_card_annual_fee", "charge", "Debit card annual fee", "ডেবিট কার্ডের বার্ষিক ফি"
        ),
        ExpectedFact(
            "credit_card_annual_fee", "charge", "Credit card annual fee", "ক্রেডিট কার্ডের বার্ষিক ফি"
        ),
        ExpectedFact("atm_withdrawal_fee", "charge", "ATM withdrawal fee", "এটিএম থেকে টাকা তোলার ফি"),
    ),
)
