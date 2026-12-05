"""Entry point for `python -m envelope_budget`."""

from __future__ import annotations

import sys

from envelope_budget.cli import main

if __name__ == "__main__":
    sys.exit(main())
