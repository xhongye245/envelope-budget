"""YAML and JSON configuration handling for envelope-budget."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from envelope_budget.errors import ConfigError

DEFAULT_CONFIG_CANDIDATES = ("budget.yaml", "budget.yml", "budget.json")

DEFAULT_ENVELOPES: dict[str, float] = {
    "food": 500.0,
    "transport": 150.0,
    "utilities": 120.0,
    "other": 200.0,
}


@dataclass(slots=True)
class BudgetConfig:
    """Parsed budget configuration."""

    currency: str
    ledger_path: Path
    envelopes: dict[str, float]
    warning_threshold_pct: float = 85.0
    config_path: Path | None = None


def resolve_config_path(explicit_path: Path | None) -> Path:
    """Find the configuration file path from flag, env var, or current directory."""
    if explicit_path is not None:
        return explicit_path.expanduser()

    env_path = os.environ.get("ENVELOPE_BUDGET_CONFIG")
    if env_path:
        return Path(env_path).expanduser()

    for candidate in DEFAULT_CONFIG_CANDIDATES:
        path = Path(candidate)
        if path.is_file():
            return path

    raise ConfigError(
        "No budget configuration found (checked budget.yaml, budget.yml, budget.json). "
        "Run 'envelope-budget init' or pass '--config PATH'."
    )


def load_config(path: Path) -> BudgetConfig:
    """Load and validate a YAML or JSON budget configuration file."""
    if not path.exists():
        raise ConfigError(f"Configuration file not found: {path}")
    if not path.is_file():
        raise ConfigError(f"Configuration path is not a file: {path}")

    raw_text = path.read_text(encoding="utf-8")
    suffix = path.suffix.lower()

    try:
        if suffix == ".json":
            data = json.loads(raw_text)
        elif suffix in {".yaml", ".yml"}:
            data = yaml.safe_load(raw_text)
        else:
            # Fallback: try JSON then YAML for custom extensions
            try:
                data = json.loads(raw_text)
            except json.JSONDecodeError:
                data = yaml.safe_load(raw_text)
    except (json.JSONDecodeError, yaml.YAMLError) as exc:
        raise ConfigError(f"Failed to parse config file {path}: {exc}") from exc

    if not isinstance(data, dict):
        raise ConfigError(f"Config root must be a mapping/object in {path}")

    return _parse_config_mapping(data, config_path=path)


def write_starter_config(
    path: Path,
    *,
    currency: str = "USD",
    ledger_name: str = "budget.db",
    fmt: str = "yaml",
    force: bool = False,
) -> Path:
    """Write a starter YAML or JSON config with generic category envelopes."""
    if path.exists() and not force:
        raise ConfigError(
            f"Configuration file already exists: {path}. Pass --force to overwrite."
        )

    clean_currency = currency.strip().upper()
    if not clean_currency:
        raise ConfigError("Currency code cannot be empty.")

    payload: dict[str, Any] = {
        "currency": clean_currency,
        "ledger": ledger_name,
        "warning_threshold_pct": 85,
        "envelopes": dict(DEFAULT_ENVELOPES),
    }

    path.parent.mkdir(parents=True, exist_ok=True)
    if fmt == "json" or path.suffix.lower() == ".json":
        path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    else:
        path.write_text(
            yaml.safe_dump(payload, sort_keys=False, allow_unicode=True),
            encoding="utf-8",
        )
    return path


def _parse_config_mapping(data: dict[str, Any], config_path: Path) -> BudgetConfig:
    currency = str(data.get("currency", "USD")).strip().upper()
    if not currency:
        raise ConfigError("Config field 'currency' cannot be empty.")

    raw_ledger = str(data.get("ledger", "budget.db")).strip()
    if not raw_ledger:
        raise ConfigError("Config field 'ledger' cannot be empty.")
    ledger_candidate = Path(raw_ledger).expanduser()
    ledger_path = (
        ledger_candidate
        if ledger_candidate.is_absolute()
        else (config_path.parent / ledger_candidate)
    )

    raw_threshold = data.get("warning_threshold_pct", 85.0)
    try:
        warning_threshold_pct = float(raw_threshold)
    except (TypeError, ValueError) as exc:
        raise ConfigError(f"Invalid 'warning_threshold_pct': {raw_threshold!r}") from exc
    if not (0 < warning_threshold_pct <= 100):
        raise ConfigError("'warning_threshold_pct' must be between 0 and 100.")

    raw_envelopes = data.get("envelopes")
    if not isinstance(raw_envelopes, dict) or not raw_envelopes:
        raise ConfigError("Config field 'envelopes' must be a non-empty category mapping.")

    envelopes: dict[str, float] = {}
    for raw_cat, raw_limit in raw_envelopes.items():
        category = str(raw_cat).strip().lower()
        if not category:
            raise ConfigError("Envelope category name cannot be empty.")
        try:
            limit = float(raw_limit)
        except (TypeError, ValueError) as exc:
            raise ConfigError(
                f"Envelope limit for '{category}' must be a number, got {raw_limit!r}."
            ) from exc
        if limit < 0:
            raise ConfigError(f"Envelope limit for '{category}' cannot be negative.")
        envelopes[category] = round(limit, 2)

    return BudgetConfig(
        currency=currency,
        ledger_path=ledger_path,
        envelopes=envelopes,
        warning_threshold_pct=warning_threshold_pct,
        config_path=config_path,
    )
