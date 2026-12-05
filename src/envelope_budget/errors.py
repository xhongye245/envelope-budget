"""Domain exceptions for envelope-budget."""

from __future__ import annotations


class BudgetError(Exception):
    """Base exception for all envelope-budget errors."""


class ConfigError(BudgetError):
    """Raised when loading, validating, or initializing config fails."""


class LedgerError(BudgetError):
    """Raised when reading or writing the local expense ledger fails."""


class ValidationError(BudgetError):
    """Raised when user inputs (dates, amounts, categories) are invalid."""
