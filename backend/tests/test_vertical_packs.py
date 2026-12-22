"""Unit tests for vertical packs (F5-3: ecommerce, bank, islamic)."""

import pytest
from agents_helpers import signed_in_owner

from app.modules.agents.disclosure import discloses_virtual_assistant
from app.verticals import VERTICAL_PACKS, get_vertical_pack
from app.verticals.base import COMMON_HANDOFF_TRIGGERS


@pytest.mark.parametrize("vertical", ["ecommerce", "bank", "islamic"])
def test_vertical_pack_has_valid_greetings_and_rules(vertical: str) -> None:
    pack = get_vertical_pack(vertical)
    assert pack.vertical == vertical
    assert len(pack.restricted_topics) > 0
    assert len(pack.handoff_triggers) > 0
    assert len(pack.rules) > 0
    assert len(pack.scenario_templates) > 0
    assert set(COMMON_HANDOFF_TRIGGERS) <= set(pack.handoff_triggers)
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


@pytest.mark.parametrize("vertical", ["ecommerce", "bank", "islamic"])
async def test_api_uses_the_pack_of_the_workspace_vertical(
    database_url: str, vertical: str
) -> None:
    pack = get_vertical_pack(vertical)
    async with signed_in_owner(database_url, vertical=vertical) as (client, _):
        res = await client.get("/api/v1/agents/vertical-pack")
        assert res.status_code == 200
        body = res.json()
        assert body["vertical"] == vertical
        assert body["requires_reviewer_approval"] is pack.requires_reviewer_approval
        assert body["restricted_topics"] == list(pack.restricted_topics)
        assert body["handoff_triggers"] == list(pack.handoff_triggers)

        draft = (await client.post("/api/v1/agents/generate", json={})).json()
        assert draft["tone"] == pack.default_tone
        assert draft["greeting"] == pack.default_greeting_bn
        assert draft["config_snapshot"]["rules"] == list(pack.rules)
