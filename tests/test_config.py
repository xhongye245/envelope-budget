"""Tests for YAML/JSON config loading and initialization."""

from __future__ import annotations

from pathlib import Path

import pytest

from envelope_budget.config import load_config, write_starter_config
from envelope_budget.errors import ConfigError


def test_load_yaml_config(fixtures_dir: Path) -> None:
    cfg = load_config(fixtures_dir / "budget.yaml")
    assert cfg.currency == "USD"
    assert cfg.ledger_path == fixtures_dir / "expenses.csv"
    assert cfg.warning_threshold_pct == 85.0
    assert cfg.envelopes == {
        "food": 500.0,
        "transport": 150.0,
        "utilities": 120.0,
        "other": 200.0,
    }


def test_load_json_config(fixtures_dir: Path) -> None:
    cfg = load_config(fixtures_dir / "budget.json")
    assert cfg.currency == "EUR"
    assert cfg.ledger_path == fixtures_dir / "ledger.db"
    assert cfg.warning_threshold_pct == 80.0
    assert cfg.envelopes["food"] == 400.0


def test_write_starter_config_and_prevent_accidental_overwrite(tmp_path: Path) -> None:
    cfg_path = tmp_path / "budget.yaml"
    write_starter_config(cfg_path, currency="cad", fmt="yaml")
    loaded = load_config(cfg_path)
    assert loaded.currency == "CAD"

    with pytest.raises(ConfigError, match="already exists"):
        write_starter_config(cfg_path, currency="USD", fmt="yaml", force=False)


def test_invalid_negative_envelope_raises(tmp_path: Path) -> None:
    bad = tmp_path / "bad.yaml"
    bad.write_text("currency: USD\nenvelopes:\n  food: -10\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="cannot be negative"):
        load_config(bad)


def test_missing_config_raises(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="Configuration file not found"):
        load_config(tmp_path / "nope.yaml")
