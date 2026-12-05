"""Tests for SQLite and CSV expense ledger backends."""

from __future__ import annotations

from pathlib import Path

import pytest

from envelope_budget.ledger import CsvLedger, SQLiteLedger, open_ledger


@pytest.mark.parametrize("filename", ["ledger.db", "ledger.csv"])
def test_ledger_crud_and_month_totals(tmp_path: Path, filename: str) -> None:
    ledger = open_ledger(tmp_path / filename)
    ledger.initialize()

    e1 = ledger.add_expense(spent_date="2026-12-01", category="Food", amount=42.5, note="Market")
    e2 = ledger.add_expense(spent_date="2026-12-03", category="food", amount=17.5, note="Bakery")
    e3 = ledger.add_expense(spent_date="2026-11-30", category="food", amount=25.0, note="Nov meal")

    assert e1.id == 1
    assert e1.category == "food"
    assert len(ledger.list_expenses()) == 3

    dec_items = ledger.list_expenses(month="2026-12")
    assert [item.id for item in dec_items] == [e1.id, e2.id]
    assert ledger.month_totals("2026-12") == {"food": 60.0}
    assert ledger.month_totals("2026-11") == {"food": 25.0}

    assert ledger.delete_expense(e3.id) is True
    assert ledger.delete_expense(999) is False
    assert len(ledger.list_expenses()) == 2


def test_open_ledger_selects_backend(tmp_path: Path) -> None:
    assert isinstance(open_ledger(tmp_path / "a.csv"), CsvLedger)
    assert isinstance(open_ledger(tmp_path / "a.db"), SQLiteLedger)
