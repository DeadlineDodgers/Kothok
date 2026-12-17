"""Smoke tests for Alembic configuration and CI pipeline."""

from pathlib import Path

from alembic.config import Config


def test_alembic_config_loads() -> None:
    """Verify alembic.ini is present and points to the alembic directory."""
    ini_path = Path(__file__).resolve().parent.parent / "alembic.ini"
    assert ini_path.is_file()
    cfg = Config(str(ini_path))
    assert cfg.get_main_option("script_location") == "alembic"
