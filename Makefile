PYTHON ?= python3
VENV ?= .venv
PY = $(VENV)/bin/python

.PHONY: help install-dev check test build smoke release-check clean
help:
	@printf '%s\n' 'install-dev  Create an isolated development environment' 'check        Compile, lint and check documentation links' 'test         Run Python and offline JavaScript tests' 'build        Build source distribution and wheel' 'smoke        Verify and install built artifacts in a temporary environment' 'release-check Run all release gates' 'clean        Remove local build artifacts only'
install-dev:
	$(PYTHON) -m venv $(VENV)
	$(PY) -m pip install -e '.[dev]'
check:
	$(PY) -m compileall -q execgear tests tooling benchmarks
	$(PY) -m ruff check execgear tests tooling benchmarks
	$(PY) tooling/check_docs.py
test:
	$(PY) -m unittest discover -v
	node --test tests/test_cell.cjs
build:
	rm -rf build dist
	$(PY) -m build --no-isolation
smoke:
	$(PY) tooling/smoke_package.py
release-check: check test build
	$(MAKE) smoke
clean:
	rm -rf build dist execgear.egg-info .ruff_cache .pytest_cache
