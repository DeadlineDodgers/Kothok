"""Unit tests for the demo seed script definitions."""

from scripts.seed import DEMO_WORKSPACES


def test_demo_workspaces_cover_all_three_verticals() -> None:
    labels = [ws.label for ws in DEMO_WORKSPACES]
    ids = [ws.workspace_id for ws in DEMO_WORKSPACES]

    assert len(DEMO_WORKSPACES) == 3
    assert len(set(ids)) == 3
    assert any("ecommerce" in label for label in labels)
    assert any("bank" in label for label in labels)
    assert any("islamic" in label for label in labels)
