"""Command-line interface for envelope-budget."""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
from collections.abc import Sequence
from datetime import date
from pathlib import Path

from envelope_budget import __version__
from envelope_budget.config import (
    BudgetConfig,
    load_config,
    resolve_config_path,
    write_starter_config,
)
from envelope_budget.errors import BudgetError, ValidationError
from envelope_budget.ledger import open_ledger
from envelope_budget.models import Expense
from envelope_budget.report import (
    build_monthly_report,
    render_report_json,
    render_report_markdown,
    render_report_table,
)

MONTH_PATTERN = re.compile(r"^\d{4}-\d{2}$")


def build_parser() -> argparse.ArgumentParser:
    """Construct the CLI parser with init, add, list, report, and delete subcommands."""
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--config",
        type=Path,
        default=argparse.SUPPRESS,
        help="Path to YAML or JSON config file (default: budget.yaml / budget.yml / budget.json).",
    )
    common.add_argument(
        "--ledger",
        type=Path,
        default=argparse.SUPPRESS,
        help="Override ledger path (.db/.sqlite or .csv) from config.",
    )

    parser = argparse.ArgumentParser(
        prog="envelope-budget",
        description="Local-first monthly envelope-budget CLI with YAML/JSON config and SQLite/CSV ledger.",
        epilog=(
            "Examples:\n"
            "  envelope-budget init\n"
            "  envelope-budget add --amount 14.50 --category food --note \"Lunch\"\n"
            "  envelope-budget list --month 2026-12\n"
            "  envelope-budget report --month 2026-12\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=None,
        help="Path to YAML or JSON config file (default: budget.yaml / budget.yml / budget.json).",
    )
    parser.add_argument(
        "--ledger",
        type=Path,
        default=None,
        help="Override ledger path (.db/.sqlite or .csv) from config.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    # init
    p_init = subparsers.add_parser(
        "init",
        parents=[common],
        help="Initialize a starter budget config and local ledger.",
    )
    p_init.add_argument(
        "--format",
        choices=("yaml", "json"),
        default="yaml",
        help="Starter config format (default: yaml).",
    )
    p_init.add_argument(
        "--currency",
        default="USD",
        help="Currency code for envelopes and reports (default: USD).",
    )
    p_init.add_argument(
        "--force",
        action="store_true",
        help="Overwrite an existing config file if present.",
    )

    # add
    p_add = subparsers.add_parser(
        "add",
        parents=[common],
        help="Record a new expense in the local ledger.",
    )
    p_add.add_argument(
        "-a",
        "--amount",
        type=float,
        required=True,
        help="Expense amount (must be positive).",
    )
    p_add.add_argument(
        "-c",
        "--category",
        required=True,
        help="Budget category name (must match config unless --allow-unknown is set).",
    )
    p_add.add_argument(
        "-d",
        "--date",
        dest="spent_date",
        default=None,
        help="Expense date in YYYY-MM-DD format (defaults to today).",
    )
    p_add.add_argument(
        "-m",
        "--note",
        default="",
        help="Optional description or merchant note.",
    )
    p_add.add_argument(
        "--allow-unknown",
        action="store_true",
        help="Allow adding an expense whose category is not configured in envelopes.",
    )

    # list
    p_list = subparsers.add_parser(
        "list",
        parents=[common],
        help="List recorded expenses from the local ledger.",
    )
    p_list.add_argument(
        "--month",
        default=None,
        help="Filter by month in YYYY-MM format.",
    )
    p_list.add_argument(
        "-c",
        "--category",
        default=None,
        help="Filter by category name.",
    )
    p_list.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Maximum number of expenses to display.",
    )
    p_list.add_argument(
        "--format",
        choices=("table", "json", "csv"),
        default="table",
        help="Output format (default: table).",
    )

    # report
    p_report = subparsers.add_parser(
        "report",
        parents=[common],
        help="Generate monthly envelope report with daily average left and warnings.",
    )
    p_report.add_argument(
        "--month",
        default=None,
        help="Target month in YYYY-MM format (defaults to current month).",
    )
    p_report.add_argument(
        "--as-of",
        default=None,
        help="Reference date in YYYY-MM-DD format for daily average left (defaults to today).",
    )
    p_report.add_argument(
        "--format",
        choices=("table", "markdown", "json"),
        default="table",
        help="Report output format (default: table).",
    )
    p_report.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Write report to file path instead of stdout.",
    )
    p_report.add_argument(
        "--strict",
        action="store_true",
        help="Return exit code 2 when any category or total is over budget.",
    )

    # delete
    p_delete = subparsers.add_parser(
        "delete",
        parents=[common],
        help="Delete an expense entry by ID.",
    )
    p_delete.add_argument(
        "expense_id",
        type=int,
        help="Numeric ID of the expense to remove.",
    )

    return parser


def _parse_iso_date(value: str | None, *, flag_name: str = "--date") -> date:
    if value is None:
        return date.today()
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValidationError(
            f"Invalid {flag_name} value '{value}'. Expected YYYY-MM-DD format."
        ) from exc


def _parse_month(value: str | None, *, default_today: date | None = None) -> str:
    if value is None:
        today = default_today or date.today()
        return f"{today.year:04d}-{today.month:02d}"
    if not MONTH_PATTERN.match(value):
        raise ValidationError(f"Invalid --month value '{value}'. Expected YYYY-MM format.")
    year, month = value.split("-")
    if not (1 <= int(month) <= 12):
        raise ValidationError(f"Invalid month number in '{value}'. Expected 01..12.")
    return f"{int(year):04d}-{int(month):02d}"


def _load_runtime_config(args: argparse.Namespace) -> BudgetConfig:
    cfg_path = resolve_config_path(args.config)
    config = load_config(cfg_path)
    if args.ledger is not None:
        config.ledger_path = args.ledger.expanduser()
    return config


def _handle_init(args: argparse.Namespace) -> int:
    default_name = "budget.json" if args.format == "json" else "budget.yaml"
    cfg_path = (args.config or Path(default_name)).expanduser()
    ledger_arg = args.ledger.expanduser() if args.ledger is not None else Path("budget.db")

    if not ledger_arg.is_absolute():
        ledger_name = str(ledger_arg)
        ledger_disk_path = cfg_path.parent / ledger_arg
    else:
        ledger_name = str(ledger_arg)
        ledger_disk_path = ledger_arg

    write_starter_config(
        cfg_path,
        currency=args.currency,
        ledger_name=ledger_name,
        fmt=args.format,
        force=args.force,
    )
    ledger = open_ledger(ledger_disk_path)
    ledger.initialize()

    print(f"Initialized config: {cfg_path}")
    print(f"Initialized ledger: {ledger_disk_path}")
    return 0


def _handle_add(args: argparse.Namespace) -> int:
    config = _load_runtime_config(args)
    if args.amount <= 0:
        raise ValidationError(f"Expense amount must be greater than 0, got {args.amount}.")

    spent_date = _parse_iso_date(args.spent_date, flag_name="--date")
    category = args.category.strip().lower()
    if not category:
        raise ValidationError("Category cannot be empty.")

    if category not in config.envelopes and not args.allow_unknown:
        valid = ", ".join(sorted(config.envelopes.keys()))
        raise ValidationError(
            f"Unknown category '{category}'. Configured categories: {valid}. "
            "Use --allow-unknown to record it anyway."
        )

    ledger = open_ledger(config.ledger_path)
    expense = ledger.add_expense(
        spent_date=spent_date.isoformat(),
        category=category,
        amount=args.amount,
        note=args.note,
    )

    month_str = expense.spent_date[:7]
    month_spent = ledger.month_totals(month_str).get(category, expense.amount)
    limit = config.envelopes.get(category)

    print(
        f"Recorded #{expense.id}: {expense.spent_date} | {expense.category} | "
        f"{expense.amount:.2f} {config.currency}"
        + (f" ({expense.note})" if expense.note else "")
    )
    if limit is not None:
        remaining = round(limit - month_spent, 2)
        if remaining < 0:
            print(
                f"WARNING: '{category}' is over budget for {month_str} by "
                f"{abs(remaining):.2f} {config.currency} "
                f"(spent {month_spent:.2f} / budget {limit:.2f}).",
                file=sys.stderr,
            )
        else:
            print(
                f"Envelope '{category}' remaining for {month_str}: "
                f"{remaining:.2f} {config.currency}"
            )
    return 0


def _handle_list(args: argparse.Namespace) -> int:
    config = _load_runtime_config(args)
    month = _parse_month(args.month) if args.month is not None else None
    if args.limit is not None and args.limit <= 0:
        raise ValidationError("--limit must be a positive integer.")

    ledger = open_ledger(config.ledger_path)
    items = ledger.list_expenses(month=month, category=args.category, limit=args.limit)

    if args.format == "json":
        sys.stdout.write(json.dumps([item.to_dict() for item in items], indent=2) + "\n")
        return 0
    if args.format == "csv":
        sys.stdout.write(_render_expenses_csv(items))
        return 0

    sys.stdout.write(_render_expenses_table(items, config.currency))
    return 0


def _handle_report(args: argparse.Namespace) -> int:
    config = _load_runtime_config(args)
    as_of = _parse_iso_date(args.as_of, flag_name="--as-of")
    month_str = _parse_month(args.month, default_today=as_of)

    ledger = open_ledger(config.ledger_path)
    report = build_monthly_report(config, month_str, ledger, as_of=as_of)

    if args.format == "json":
        rendered = render_report_json(report)
    elif args.format == "markdown":
        rendered = render_report_markdown(report)
    else:
        rendered = render_report_table(report)

    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(rendered, encoding="utf-8")
        print(f"Wrote report to {args.out}", file=sys.stderr)
    else:
        sys.stdout.write(rendered)

    if args.strict and report.has_over_budget:
        return 2
    return 0


def _handle_delete(args: argparse.Namespace) -> int:
    config = _load_runtime_config(args)
    ledger = open_ledger(config.ledger_path)
    deleted = ledger.delete_expense(args.expense_id)
    if not deleted:
        raise ValidationError(f"Expense #{args.expense_id} was not found in {config.ledger_path}.")
    print(f"Deleted expense #{args.expense_id}.")
    return 0


def _render_expenses_table(items: list[Expense], currency: str) -> str:
    if not items:
        return "No expenses recorded for the selected filter.\n"

    headers = ("ID", "Date", "Category", f"Amount ({currency})", "Note")
    rows = [
        (
            str(item.id),
            item.spent_date,
            item.category,
            f"{item.amount:,.2f}",
            item.note,
        )
        for item in items
    ]
    all_rows = [headers, *rows]
    widths = [max(len(r[col]) for r in all_rows) for col in range(len(headers))]

    def fmt(values: tuple[str, ...]) -> str:
        cols: list[str] = []
        for idx, val in enumerate(values):
            if idx in (0, 3):
                cols.append(val.rjust(widths[idx]))
            else:
                cols.append(val.ljust(widths[idx]))
        return " | ".join(cols)

    sep = "-+-".join("-" * w for w in widths)
    total = round(sum(item.amount for item in items), 2)
    lines = [fmt(headers), sep, *(fmt(row) for row in rows), sep, f"Count: {len(items)} | Total: {total:,.2f} {currency}"]
    return "\n".join(lines) + "\n"


def _render_expenses_csv(items: list[Expense]) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(
        buf,
        fieldnames=("id", "spent_date", "category", "amount", "note", "created_at"),
    )
    writer.writeheader()
    for item in items:
        writer.writerow(item.to_dict())
    return buf.getvalue()


def run_cli(argv: Sequence[str] | None = None) -> int:
    """Execute envelope-budget CLI and return exit code."""
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    handlers = {
        "init": _handle_init,
        "add": _handle_add,
        "list": _handle_list,
        "report": _handle_report,
        "delete": _handle_delete,
    }

    try:
        return handlers[args.command](args)
    except BudgetError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


def main() -> int:
    """Console script entry point."""
    return run_cli()
