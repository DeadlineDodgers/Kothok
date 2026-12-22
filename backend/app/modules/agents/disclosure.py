"""Checks that a greeting tells the customer they are talking to a virtual assistant (FR-5.03)."""

import re
import unicodedata


def _nfc(value: str) -> str:
    return unicodedata.normalize("NFC", value)


_KIND = _nfc(r"(?:virtual|ভার্চুয়াল|ai|এআই)")
# "bot" must be a whole word, so "both" and "bottle" do not count.
_NOUN = _nfc(
    r"(?:assistant|agent|(?:chat)?bots?(?![a-z])"
    r"|অ্যাসিস্ট্যান্ট|এসিস্ট্যান্ট|সহকারী|এজেন্ট|চ্যাটবট)"
)
# Up to two words may sit between, as in "AI-powered shop assistant".
_CLAIM = rf"(?<![a-z]){_KIND}(?:[\s-]+[^\s.!?।]+){{0,2}}?[\s-]+{_NOUN}"

_DISCLOSURE = re.compile(_CLAIM, re.IGNORECASE)
_DENIAL = re.compile(
    rf"(?:\bnot|n['’]t)\s+(?:an?\s+|your\s+)?{_CLAIM}|{_CLAIM}\s+{_nfc('(?:নই|নয়|না)')}(?=[\s।,.!?]|$)",
    re.IGNORECASE,
)


def discloses_virtual_assistant(greeting: str) -> bool:
    """Return True if the greeting says, and does not deny, that it is a virtual assistant."""
    text = _nfc(greeting)
    return bool(_DISCLOSURE.search(text)) and not _DENIAL.search(text)
