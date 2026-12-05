"""End-to-end CLI tests for envelope-budget."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from envelope_budget.cli import run_cli


def test_cli_full_workflow_sqlite(tmp_path: Path, capsys) -> None:
    cfg = tmp_path / "budget.yaml"
    db = tmp_path / "budget.db"

    assert run_cli(["init", "--config", str(cfg), "--ledger", str(db), "--currency", "USD"]) == 0
    assert cfg.is_file()
    assert db.is_file()

    assert (
        run_cli(
            [
                "add",
                "--config",
                str(cfg),
                "--amount",
                "45.50",
                "--category",
                "food",
                "--date",
                "2026-12-02",
                "--note",
                "Groceries",
            ]
        )
        == 0
    )
    assert (
        run_cli(
            [
                "add",
                "--config",
                str(cfg),
                "--amount",
                "250.00",
                "--category",
                "other",
                "--date",
                "2026-12-03",
                "--note",
                "Hardware",
            ]
        )
        == 0
    )
    capsys.readouterr()

    assert run_cli(["list", "--config", str(cfg), "--month", "2026-12", "--format", "json"]) == 0
    listed = json.loads(capsys.readouterr().out)
    assert len(listed) == 2

    # Strict report returns exit code 2 when over budget
    report_code = run_cli(
        [
            "report",
            "--config",
            str(cfg),
            "--month",
            "2026-12",
            "--as-of",
            "2026-12-10",
            "--strict",
        ]
    )
    assert report_code == 2
    report_out = capsys.readouterr().out
    assert "OVER BUDGET" in report_out
    assert "WARNINGS:" in report_out

    # Delete the over-budget item and verify report passes strict mode
    assert run_cli(["delete", "--config", str(cfg), "2"]) == 0
    capsys.readouterr()
    assert (
        run_cli(
            [
                "report",
                "--config",
                str(cfg),
                "--month",
                "2026-12",
                "--as-of",
                "2026-12-10",
                "--strict",
            ]
        )
        == 0
    )


def test_cli_add_rejects_unknown_category_by_default(tmp_path: Path, capsys) -> None:
    cfg = tmp_path / "budget.json"
    db = tmp_path / "budget.db"
    assert run_cli(["init", "--config", str(cfg), "--ledger", str(db), "--format", "json"]) == 0
    capsys.readouterr()

    code = run_cli(
        ["add", "--config", str(cfg), "--amount", "12.00", "--category", "travel"]
    )
    assert code == 1
    err = capsys.readouterr().err
    assert "Unknown category 'travel'" in err


def test_cli_help_works() -> None:
    proc = subprocess.run(
        [sys.executable, "-m", "envelope_budget", "--help"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0
    for cmd in ("init", "add", "list", "report", "delete"):
        assert cmd in proc.stdout


def test_cli_global_flags_work_before_subcommand(fixtures_dir: Path, capsys) -> None:
    code = run_cli(
        [
            "--config",
            str(fixtures_dir / "budget.yaml"),
            "report",
            "--month",
            "2026-12",
            "--as-of",
            "2026-12-15",
        ]
    )
    assert code == 0
    out = capsys.readouterr().out
    assert "Envelope Budget Report — 2026-12" in out

