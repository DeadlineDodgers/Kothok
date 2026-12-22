"""Unit tests for vertical packs (F5-3: ecommerce, bank, islamic)."""

import pytest

from app.modules.agents.disclosure import discloses_virtual_assistant
from app.verticals import VERTICAL_PACKS, get_vertical_pack


@pytest.mark.parametrize("vertical", ["ecommerce", "bank", "islamic"])
def test_vertical_pack_has_valid_greetings_and_rules(vertical: str) -> None:
    pack = get_vertical_pack(vertical)
    assert pack.vertical == vertical
    assert len(pack.restricted_topics) > 0
    assert len(pack.handoff_triggers) > 0
    assert len(pack.rules) > 0
    assert len(pack.scenario_templates) > 0
    assert discloses_virtual_assistant(pack.default_greeting_en)
    assert discloses_virtual_assistant(pack.default_greeting_bn)


def test_reviewer_approval_gates_by_vertical() -> None:
    assert get_vertical_pack("ecommerce").requires_reviewer_approval is False
    assert get_vertical_pack("bank").requires_reviewer_approval is True
    assert get_vertical_pack("islamic").requires_reviewer_approval is True


def test_snapshot_dict_contains_vertical_rules() -> None:
    snapshot = get_vertical_pack("bank").to_snapshot_dict()
    assert snapshot["vertical"] == "bank"
    assert snapshot["requires_reviewer_approval"] is True
    assert "lost_or_stolen_card" in snapshot["handoff_triggers"]
    assert "personal_account_data" in snapshot["restricted_topics"]


def test_unknown_vertical_raises_value_error() -> None:
    assert len(VERTICAL_PACKS) == 3
    with pytest.raises(ValueError, match="Unknown vertical"):
        get_vertical_pack("clinic")
