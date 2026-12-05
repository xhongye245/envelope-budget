"""Tests for monthly budget reporting, daily average left, and warnings."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from envelope_budget.config import load_config
from envelope_budget.ledger import open_ledger
from envelope_budget.report import (
    build_monthly_report,
    calculate_days_remaining,
    render_report_json,
    render_report_markdown,
    render_report_table,
)


def test_calculate_days_remaining() -> None:
    assert calculate_days_remaining(2026, 12, date(2026, 12, 15)) == (31, 17)
    assert calculate_days_remaining(2026, 12, date(2026, 12, 31)) == (31, 1)
    assert calculate_days_remaining(2026, 11, date(2026, 12, 1)) == (30, 0)
    assert calculate_days_remaining(2027, 1, date(2026, 12, 15)) == (31, 31)


def test_build_monthly_report_from_fixtures(fixtures_dir: Path) -> None:
    cfg = load_config(fixtures_dir / "budget.yaml")
    ledger = open_ledger(cfg.ledger_path)

    report = build_monthly_report(
        cfg,
        "2026-12",
        ledger,
        as_of=date(2026, 12, 15),
    )

    assert report.days_in_month == 31
    assert report.days_remaining == 17
    by_cat = {row.category: row for row in report.rows}

    # food: 500 - 120 = 380 remaining / 17 days = 22.35
    assert by_cat["food"].spent == 120.0
    assert by_cat["food"].remaining == 380.0
    assert by_cat["food"].daily_avg_left == pytest.approx(22.35)
    assert by_cat["food"].status == "OK"

    # utilities: 108 / 120 = 90.0% (>= 85% threshold) -> NEAR LIMIT
    assert by_cat["utilities"].status == "NEAR LIMIT"

    # other: spent 230 / budget 200 -> OVER BUDGET, daily_avg_left = 0.0
    assert by_cat["other"].remaining == -30.0
    assert by_cat["other"].daily_avg_left == 0.0
    assert by_cat["other"].status == "OVER BUDGET"

    assert report.has_over_budget is True
    assert any("Category 'other' is over budget by 30.00 USD" in w for w in report.warnings)


def test_render_report_formats(fixtures_dir: Path) -> None:
    cfg = load_config(fixtures_dir / "budget.yaml")
    ledger = open_ledger(cfg.ledger_path)
    report = build_monthly_report(cfg, "2026-12", ledger, as_of=date(2026, 12, 15))

    table = render_report_table(report)
    assert "Envelope Budget Report — 2026-12" in table
    assert "WARNINGS:" in table
    assert "OVER BUDGET" in table

    md = render_report_markdown(report)
    assert "# Envelope Budget Report — 2026-12" in md
    assert "| other | 200.00 | 230.00 | -30.00 |" in md
    assert "## Warnings" in md

    parsed = json.loads(render_report_json(report))
    assert parsed["month"] == "2026-12"
    assert parsed["totals"]["spent"] == 503.0
