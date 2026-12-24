VENV_PY := $(wildcard .venv/bin/python)
PYTHON ?= $(if $(VENV_PY),$(VENV_PY),python3)
export PYTHONPATH := src

.PHONY: setup extract samples test eval stress

setup:
	python3 -m venv .venv
	.venv/bin/python -m pip install -q -r requirements-dev.txt

# Prints only the JSON to stdout. Reasons for review go to stderr.
extract:
	@test -n "$(FILE)" || { echo "usage: make extract FILE=<path>" >&2; exit 2; }
	@$(PYTHON) -m co_extract "$(FILE)"

samples:
	@$(PYTHON) -m co_extract.batch samples outputs
	@$(PYTHON) -m co_extract.batch tests/fixtures outputs/fixtures

test:
	@$(PYTHON) -m pytest -q tests

eval:
	@$(PYTHON) eval/evaluate.py

stress:
	@$(PYTHON) eval/stress.py
