PYTHON ?= python3

.PHONY: help install test sample clean

help:
	@echo "Targets: install, test, sample, clean"

install:
	$(PYTHON) -m pip install -e ".[dev]"

test:
	pytest

sample:
	envelope-budget --config examples/budget.yaml --ledger examples/expenses.csv report --month 2026-12 --as-of 2026-12-15 --out examples/sample-report.txt

clean:
	rm -rf build dist *.egg-info .pytest_cache src/*.egg-info
	find . -type d -name "__pycache__" -exec rm -rf {} +
