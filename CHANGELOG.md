# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-05

### Added
- Initial release of `envelope-budget` local-first CLI and Python package.
- YAML and JSON envelope configuration loader and starter initializer (`init`).
- Local SQLite and CSV expense ledger backends (`add`, `list`, `delete`).
- Monthly budget reporting (`report`) with spent vs. remaining, daily average left in the month, near-limit alerts, and explicit over-budget warnings.
- Table, Markdown, JSON, and CSV output formatting options.
- Fixture-backed `pytest` test suite and GitHub Actions CI workflow.
