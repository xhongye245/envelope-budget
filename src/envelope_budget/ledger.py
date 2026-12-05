"""Local SQLite and CSV ledger storage backends for envelope-budget."""

from __future__ import annotations

import csv
import sqlite3
from abc import ABC, abstractmethod
from datetime import UTC, datetime
from pathlib import Path

from envelope_budget.errors import LedgerError
from envelope_budget.models import Expense

CSV_FIELDS = ("id", "spent_date", "category", "amount", "note", "created_at")


class LedgerStore(ABC):
    """Abstract interface for local expense ledger backends."""

    def __init__(self, path: Path) -> None:
        self.path = path

    @abstractmethod
    def initialize(self) -> None:
        """Create the ledger file/schema if it does not yet exist."""

    @abstractmethod
    def add_expense(
        self,
        *,
        spent_date: str,
        category: str,
        amount: float,
        note: str = "",
    ) -> Expense:
        """Persist a new expense record and return it with assigned ID."""

    @abstractmethod
    def list_expenses(
        self,
        *,
        month: str | None = None,
        category: str | None = None,
        limit: int | None = None,
    ) -> list[Expense]:
        """List expenses filtered optionally by YYYY-MM month, category, and limit."""

    @abstractmethod
    def delete_expense(self, expense_id: int) -> bool:
        """Delete an expense by ID; return True if a row was removed."""

    def month_totals(self, month: str) -> dict[str, float]:
        """Aggregate total spending per category for a given YYYY-MM month."""
        totals: dict[str, float] = {}
        for item in self.list_expenses(month=month):
            totals[item.category] = round(totals.get(item.category, 0.0) + item.amount, 2)
        return totals


class SQLiteLedger(LedgerStore):
    """SQLite-backed local expense ledger."""

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        conn = self._connect()
        try:
            with conn:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS expenses (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        spent_date TEXT NOT NULL,
                        category TEXT NOT NULL,
                        amount REAL NOT NULL,
                        note TEXT NOT NULL DEFAULT '',
                        created_at TEXT NOT NULL
                    )
                    """
                )
                conn.execute(
                    "CREATE INDEX IF NOT EXISTS idx_expenses_date ON expenses(spent_date)"
                )
                conn.execute(
                    "CREATE INDEX IF NOT EXISTS idx_expenses_category ON expenses(category)"
                )
        except sqlite3.Error as exc:
            raise LedgerError(f"Failed to initialize SQLite ledger {self.path}: {exc}") from exc
        finally:
            conn.close()

    def add_expense(
        self,
        *,
        spent_date: str,
        category: str,
        amount: float,
        note: str = "",
    ) -> Expense:
        self.initialize()
        created_at = _utc_now_iso()
        clean_category = category.strip().lower()
        clean_amount = round(amount, 2)
        clean_note = note.strip()

        conn = self._connect()
        try:
            with conn:
                cursor = conn.execute(
                    """
                    INSERT INTO expenses (spent_date, category, amount, note, created_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (spent_date, clean_category, clean_amount, clean_note, created_at),
                )
                row_id = int(cursor.lastrowid or 0)
        except sqlite3.Error as exc:
            raise LedgerError(f"Failed to insert expense into {self.path}: {exc}") from exc
        finally:
            conn.close()

        return Expense(
            id=row_id,
            spent_date=spent_date,
            category=clean_category,
            amount=clean_amount,
            note=clean_note,
            created_at=created_at,
        )

    def list_expenses(
        self,
        *,
        month: str | None = None,
        category: str | None = None,
        limit: int | None = None,
    ) -> list[Expense]:
        if not self.path.exists():
            return []

        clauses: list[str] = []
        params: list[object] = []

        if month is not None:
            clauses.append("spent_date LIKE ?")
            params.append(f"{month}-%")
        if category is not None:
            clauses.append("category = ?")
            params.append(category.strip().lower())

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        limit_sql = "LIMIT ?" if limit is not None else ""
        if limit is not None:
            params.append(limit)

        query = (
            f"SELECT id, spent_date, category, amount, note, created_at "
            f"FROM expenses {where_sql} ORDER BY spent_date ASC, id ASC {limit_sql}"
        )

        conn = self._connect()
        try:
            rows = conn.execute(query, params).fetchall()
        except sqlite3.Error as exc:
            raise LedgerError(f"Failed to query SQLite ledger {self.path}: {exc}") from exc
        finally:
            conn.close()

        return [
            Expense(
                id=int(row[0]),
                spent_date=str(row[1]),
                category=str(row[2]),
                amount=round(float(row[3]), 2),
                note=str(row[4]),
                created_at=str(row[5]),
            )
            for row in rows
        ]

    def delete_expense(self, expense_id: int) -> bool:
        if not self.path.exists():
            return False
        conn = self._connect()
        try:
            with conn:
                cursor = conn.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
                return cursor.rowcount > 0
        except sqlite3.Error as exc:
            raise LedgerError(f"Failed to delete expense #{expense_id}: {exc}") from exc
        finally:
            conn.close()

    def _connect(self) -> sqlite3.Connection:
        try:
            return sqlite3.connect(self.path)
        except sqlite3.Error as exc:
            raise LedgerError(f"Unable to open SQLite ledger {self.path}: {exc}") from exc


class CsvLedger(LedgerStore):
    """CSV-backed local expense ledger."""

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.exists():
            return
        try:
            with self.path.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
                writer.writeheader()
        except OSError as exc:
            raise LedgerError(f"Failed to initialize CSV ledger {self.path}: {exc}") from exc

    def add_expense(
        self,
        *,
        spent_date: str,
        category: str,
        amount: float,
        note: str = "",
    ) -> Expense:
        self.initialize()
        existing = self._read_all()
        next_id = max((item.id for item in existing), default=0) + 1
        expense = Expense(
            id=next_id,
            spent_date=spent_date,
            category=category.strip().lower(),
            amount=round(amount, 2),
            note=note.strip(),
            created_at=_utc_now_iso(),
        )
        existing.append(expense)
        self._write_all(existing)
        return expense

    def list_expenses(
        self,
        *,
        month: str | None = None,
        category: str | None = None,
        limit: int | None = None,
    ) -> list[Expense]:
        if not self.path.exists():
            return []

        items = self._read_all()
        if month is not None:
            prefix = f"{month}-"
            items = [item for item in items if item.spent_date.startswith(prefix)]
        if category is not None:
            target_cat = category.strip().lower()
            items = [item for item in items if item.category == target_cat]

        items.sort(key=lambda item: (item.spent_date, item.id))
        if limit is not None:
            items = items[:limit]
        return items

    def delete_expense(self, expense_id: int) -> bool:
        if not self.path.exists():
            return False
        items = self._read_all()
        remaining = [item for item in items if item.id != expense_id]
        if len(remaining) == len(items):
            return False
        self._write_all(remaining)
        return True

    def _read_all(self) -> list[Expense]:
        try:
            with self.path.open("r", encoding="utf-8", newline="") as handle:
                reader = csv.DictReader(handle)
                if reader.fieldnames is None:
                    return []
                items: list[Expense] = []
                for idx, row in enumerate(reader, start=1):
                    items.append(
                        Expense(
                            id=int(row["id"]) if row.get("id") else idx,
                            spent_date=str(row["spent_date"]).strip(),
                            category=str(row["category"]).strip().lower(),
                            amount=round(float(row["amount"]), 2),
                            note=str(row.get("note", "")),
                            created_at=str(row.get("created_at", "")),
                        )
                    )
                return items
        except (OSError, KeyError, ValueError) as exc:
            raise LedgerError(f"Failed to read CSV ledger {self.path}: {exc}") from exc

    def _write_all(self, items: list[Expense]) -> None:
        try:
            with self.path.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
                writer.writeheader()
                for item in items:
                    writer.writerow(item.to_dict())
        except OSError as exc:
            raise LedgerError(f"Failed to write CSV ledger {self.path}: {exc}") from exc


def open_ledger(path: Path) -> LedgerStore:
    """Instantiate the appropriate LedgerStore based on file extension."""
    if path.suffix.lower() == ".csv":
        return CsvLedger(path)
    return SQLiteLedger(path)


def _utc_now_iso() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat()
