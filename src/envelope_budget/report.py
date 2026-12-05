"""Monthly budget calculations and report formatters."""

from __future__ import annotations

import calendar
import json
from datetime import date

from envelope_budget.config import BudgetConfig
from envelope_budget.ledger import LedgerStore
from envelope_budget.models import CategoryReportRow, MonthlyReport


def calculate_days_remaining(year: int, month: int, as_of: date) -> tuple[int, int]:
    """Return (days_in_month, days_remaining_inclusive) for the target month."""
    days_in_month = calendar.monthrange(year, month)[1]
    target_ym = (year, month)
    as_of_ym = (as_of.year, as_of.month)

    if target_ym < as_of_ym:
        return days_in_month, 0
    if target_ym > as_of_ym:
        return days_in_month, days_in_month
    return days_in_month, max(days_in_month - as_of.day + 1, 1)


def build_monthly_report(
    config: BudgetConfig,
    month_str: str,
    ledger: LedgerStore,
    *,
    as_of: date | None = None,
) -> MonthlyReport:
    """Compute spent vs remaining, daily average left, and over-budget warnings."""
    year_str, mon_str = month_str.split("-")
    year, month = int(year_str), int(mon_str)
    ref_date = as_of or date.today()

    days_in_month, days_remaining = calculate_days_remaining(year, month, ref_date)
    spent_by_cat = ledger.month_totals(month_str)

    ordered_categories = list(config.envelopes.keys())
    for extra_cat in sorted(spent_by_cat.keys()):
        if extra_cat not in config.envelopes:
            ordered_categories.append(extra_cat)

    rows: list[CategoryReportRow] = []
    warnings: list[str] = []

    for category in ordered_categories:
        budget = round(config.envelopes.get(category, 0.0), 2)
        spent = round(spent_by_cat.get(category, 0.0), 2)
        remaining = round(budget - spent, 2)

        if budget > 0:
            used_pct = round((spent / budget) * 100.0, 1)
        elif spent > 0:
            used_pct = 100.0
        else:
            used_pct = 0.0

        daily_avg_left = (
            round(max(remaining, 0.0) / days_remaining, 2)
            if days_remaining > 0
            else 0.0
        )

        if spent > budget:
            status = "OVER BUDGET"
            over_by = round(spent - budget, 2)
            warnings.append(
                f"Category '{category}' is over budget by {over_by:.2f} {config.currency} "
                f"(spent {spent:.2f} / budget {budget:.2f})."
            )
        elif used_pct >= config.warning_threshold_pct:
            status = "NEAR LIMIT"
        else:
            status = "OK"

        rows.append(
            CategoryReportRow(
                category=category,
                budget=budget,
                spent=spent,
                remaining=remaining,
                used_pct=used_pct,
                daily_avg_left=daily_avg_left,
                status=status,
            )
        )

    total_budget = round(sum(row.budget for row in rows), 2)
    total_spent = round(sum(row.spent for row in rows), 2)
    total_remaining = round(total_budget - total_spent, 2)
    total_daily_avg_left = (
        round(max(total_remaining, 0.0) / days_remaining, 2)
        if days_remaining > 0
        else 0.0
    )

    if total_spent > total_budget:
        total_over = round(total_spent - total_budget, 2)
        warnings.append(
            f"Total monthly spending exceeds total budget by {total_over:.2f} {config.currency} "
            f"(spent {total_spent:.2f} / budget {total_budget:.2f})."
        )

    return MonthlyReport(
        month=month_str,
        as_of_date=ref_date.isoformat(),
        currency=config.currency,
        days_in_month=days_in_month,
        days_remaining=days_remaining,
        rows=rows,
        total_budget=total_budget,
        total_spent=total_spent,
        total_remaining=total_remaining,
        total_daily_avg_left=total_daily_avg_left,
        warnings=warnings,
    )


def render_report_table(report: MonthlyReport) -> str:
    """Render a monthly budget report as a clean plain-text terminal table."""
    headers = (
        "Category",
        f"Budget ({report.currency})",
        f"Spent ({report.currency})",
        "Remaining",
        "Used %",
        "Daily Avg Left",
        "Status",
    )
    table_rows: list[tuple[str, ...]] = [
        (
            row.category,
            f"{row.budget:,.2f}",
            f"{row.spent:,.2f}",
            f"{row.remaining:,.2f}",
            f"{row.used_pct:.1f}%",
            f"{row.daily_avg_left:,.2f}",
            row.status,
        )
        for row in report.rows
    ]
    total_pct = (
        round((report.total_spent / report.total_budget) * 100.0, 1)
        if report.total_budget > 0
        else (100.0 if report.total_spent > 0 else 0.0)
    )
    total_row = (
        "TOTAL",
        f"{report.total_budget:,.2f}",
        f"{report.total_spent:,.2f}",
        f"{report.total_remaining:,.2f}",
        f"{total_pct:.1f}%",
        f"{report.total_daily_avg_left:,.2f}",
        "OVER BUDGET" if report.total_spent > report.total_budget else "OK",
    )

    all_rows = [headers, *table_rows, total_row]
    widths = [max(len(r[col]) for r in all_rows) for col in range(len(headers))]

    def fmt_row(values: tuple[str, ...]) -> str:
        formatted: list[str] = []
        for idx, val in enumerate(values):
            if idx in (0, 6):
                formatted.append(val.ljust(widths[idx]))
            else:
                formatted.append(val.rjust(widths[idx]))
        return " | ".join(formatted)

    sep = "-+-".join("-" * w for w in widths)
    lines = [
        f"Envelope Budget Report — {report.month} (as of {report.as_of_date})",
        f"Currency: {report.currency} | Days in month: {report.days_in_month} | "
        f"Days left (incl. as-of): {report.days_remaining}",
        "",
        fmt_row(headers),
        sep,
    ]
    for row in table_rows:
        lines.append(fmt_row(row))
    lines.append(sep)
    lines.append(fmt_row(total_row))

    if report.warnings:
        lines.append("")
        lines.append("WARNINGS:")
        for warning in report.warnings:
            lines.append(f"  ! {warning}")

    return "\n".join(lines) + "\n"


def render_report_markdown(report: MonthlyReport) -> str:
    """Render a monthly budget report as Markdown."""
    lines = [
        f"# Envelope Budget Report — {report.month}",
        "",
        f"- **As-Of Date**: `{report.as_of_date}`",
        f"- **Currency**: `{report.currency}`",
        f"- **Days in Month**: `{report.days_in_month}`",
        f"- **Days Remaining (incl. as-of)**: `{report.days_remaining}`",
        "",
        "| Category | Budget | Spent | Remaining | Used % | Daily Avg Left | Status |",
        "| :--- | ---: | ---: | ---: | ---: | ---: | :--- |",
    ]
    for row in report.rows:
        lines.append(
            f"| {row.category} | {row.budget:,.2f} | {row.spent:,.2f} | "
            f"{row.remaining:,.2f} | {row.used_pct:.1f}% | "
            f"{row.daily_avg_left:,.2f} | {row.status} |"
        )

    total_pct = (
        round((report.total_spent / report.total_budget) * 100.0, 1)
        if report.total_budget > 0
        else (100.0 if report.total_spent > 0 else 0.0)
    )
    total_status = "OVER BUDGET" if report.total_spent > report.total_budget else "OK"
    lines.append(
        f"| **TOTAL** | **{report.total_budget:,.2f}** | **{report.total_spent:,.2f}** | "
        f"**{report.total_remaining:,.2f}** | **{total_pct:.1f}%** | "
        f"**{report.total_daily_avg_left:,.2f}** | **{total_status}** |"
    )

    if report.warnings:
        lines.append("")
        lines.append("## Warnings")
        lines.append("")
        for warning in report.warnings:
            lines.append(f"- **Warning:** {warning}")

    return "\n".join(lines) + "\n"


def render_report_json(report: MonthlyReport) -> str:
    """Render a monthly budget report as JSON."""
    return json.dumps(report.to_dict(), indent=2) + "\n"
