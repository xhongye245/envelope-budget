"""Core data models for envelope-budget."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class Expense:
    """Single expense entry stored in the local ledger."""

    id: int
    spent_date: str
    category: str
    amount: float
    note: str = ""
    created_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Serialize expense entry to a JSON-compatible dictionary."""
        return {
            "id": self.id,
            "spent_date": self.spent_date,
            "category": self.category,
            "amount": self.amount,
            "note": self.note,
            "created_at": self.created_at,
        }


@dataclass(frozen=True, slots=True)
class CategoryReportRow:
    """Monthly budget breakdown for a single category."""

    category: str
    budget: float
    spent: float
    remaining: float
    used_pct: float
    daily_avg_left: float
    status: str

    def to_dict(self) -> dict[str, Any]:
        """Serialize category row to a JSON-compatible dictionary."""
        return {
            "category": self.category,
            "budget": self.budget,
            "spent": self.spent,
            "remaining": self.remaining,
            "used_pct": self.used_pct,
            "daily_avg_left": self.daily_avg_left,
            "status": self.status,
        }


@dataclass(frozen=True, slots=True)
class MonthlyReport:
    """Aggregated monthly envelope report."""

    month: str
    as_of_date: str
    currency: str
    days_in_month: int
    days_remaining: int
    rows: list[CategoryReportRow] = field(default_factory=list)
    total_budget: float = 0.0
    total_spent: float = 0.0
    total_remaining: float = 0.0
    total_daily_avg_left: float = 0.0
    warnings: list[str] = field(default_factory=list)

    @property
    def has_over_budget(self) -> bool:
        """Return True if at least one category or total exceeded budget."""
        return len(self.warnings) > 0

    def to_dict(self) -> dict[str, Any]:
        """Serialize full report to a JSON-compatible dictionary."""
        return {
            "month": self.month,
            "as_of_date": self.as_of_date,
            "currency": self.currency,
            "days_in_month": self.days_in_month,
            "days_remaining": self.days_remaining,
            "rows": [row.to_dict() for row in self.rows],
            "totals": {
                "budget": self.total_budget,
                "spent": self.total_spent,
                "remaining": self.total_remaining,
                "daily_avg_left": self.total_daily_avg_left,
            },
            "warnings": list(self.warnings),
        }
