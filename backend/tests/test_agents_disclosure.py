"""Unit tests for the virtual assistant disclosure check (FR-5.03)."""

import pytest

from app.modules.agents.disclosure import discloses_virtual_assistant


@pytest.mark.parametrize(
    "greeting",
    [
        "Hello! I am an AI virtual assistant. How can I help?",
        "Hi, I'm the shop's AI-powered assistant.",
        "I am not a human, I am a virtual assistant.",
        "হ্যালো! আমি একটি এআই ভার্চুয়াল অ্যাসিস্ট্যান্ট। কীভাবে সাহায্য করতে পারি?",
        "আসসালামু আলাইকুম, আমি দোকানের ভার্চুয়াল সহকারী।",
        "আমি Dhaka Books-এর AI অ্যাসিস্ট্যান্ট।",
        "I am an AI chatbot.",
        "Hi, I'm the shop's AI bot!",
        "Hello, you are chatting with a virtual chat bot.",
        "আমি একটি এআই চ্যাটবট।",
    ],
)
def test_greeting_that_discloses_is_accepted(greeting: str) -> None:
    assert discloses_virtual_assistant(greeting) is True


@pytest.mark.parametrize(
    "greeting",
    [
        "Hello! How can I help you today?",
        "Hi, I am Rahim, your sales assistant.",
        "I am not an AI assistant, I am a real person.",
        "হ্যালো! আমি রহিম, আপনার সহকারী।",
        "আমি এআই অ্যাসিস্ট্যান্ট নই।",
        "Said the main assistant.",
        "I am not an AI chatbot, I am a real person.",
        "I'm not a bot.",
        "আমি এআই চ্যাটবট নই।",
        "We sell AI and virtual gadgets, both online and in store.",
        "Ask me about our AI bottle.",
    ],
)
def test_greeting_that_hides_or_denies_is_rejected(greeting: str) -> None:
    assert discloses_virtual_assistant(greeting) is False
