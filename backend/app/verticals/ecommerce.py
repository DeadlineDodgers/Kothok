"""E-commerce vertical pack (VR-E-01..VR-E-04)."""

from app.verticals.base import COMMON_HANDOFF_TRIGGERS, ExpectedFact, VerticalPack

ECOMMERCE_PACK = VerticalPack(
    vertical="ecommerce",
    requires_reviewer_approval=False,
    restricted_topics=(
        "unverified_price_or_discount",
        "unverified_stock_level",
        "unconfirmed_order_action",
    ),
    handoff_triggers=(
        "payment_dispute",
        "damaged_or_wrong_item",
        *COMMON_HANDOFF_TRIGGERS,
    ),
    rules=(
        "Never state a price, discount, delivery charge, or stock level not in "
        "approved content (VR-E-01).",
        "Support product lookup by name, category, and price range from approved "
        "content (VR-E-02).",
        "Answer delivery, return, and refund policy questions strictly from "
        "approved content (VR-E-03).",
        "Hand off payment disputes and damaged-goods complaints to human staff (VR-E-04).",
    ),
    default_tone="friendly",
    default_voice="bn-BD-default",
    default_greeting_en=(
        "Hello! I am an AI virtual assistant. How can I help you with our "
        "products or delivery today?"
    ),
    default_greeting_bn=(
        "আসসালামু আলাইকুম! আমি একটি এআই ভার্চুয়াল অ্যাসিস্ট্যান্ট। পণ্য, দাম বা ডেলিভারি নিয়ে কীভাবে সাহায্য করতে পারি?"
    ),
    scenario_templates=(
        "known_product_price",
        "unknown_return_policy",
        "payment_dispute_handoff",
        "damaged_goods_handoff",
    ),
    expected_facts=(
        ExpectedFact(
            "delivery_charge.inside_dhaka",
            "charge",
            "Delivery charge inside Dhaka",
            "ঢাকার ভিতরে ডেলিভারি চার্জ",
        ),
        ExpectedFact(
            "delivery_charge.outside_dhaka",
            "charge",
            "Delivery charge outside Dhaka",
            "ঢাকার বাইরে ডেলিভারি চার্জ",
        ),
        ExpectedFact("delivery_time", "policy", "Delivery time", "ডেলিভারির সময়"),
        ExpectedFact("return_policy", "policy", "Return policy", "পণ্য ফেরতের নিয়ম"),
        ExpectedFact("refund_policy", "policy", "Refund policy", "টাকা ফেরতের নিয়ম"),
        ExpectedFact("payment_methods", "policy", "Payment methods", "পেমেন্টের উপায়"),
        ExpectedFact("business_hours", "hours", "Business hours", "কাজের সময়"),
        ExpectedFact("contact_phone", "contact", "Phone number", "ফোন নম্বর"),
        ExpectedFact("business_address", "branch", "Business address", "ব্যবসার ঠিকানা"),
    ),
)
