## Install environment from scratch (uv + deps + dev deps)
.PHONY: setup
setup:
	uv sync --all-groups

## Run all checks (no fixes): style + types
.PHONY: check
check:
	uv run ruff format --check .
	uv run ruff check .
	uv run mypy .

## Lint only (no fixes)
.PHONY: lint
lint:
	uv run ruff format --check .
	uv run ruff check .

## Format code (mutates files)
.PHONY: format
format:
	uv run ruff check --fix .
	uv run ruff format .

## Run tests
.PHONY: test
test:
	uv run pytest tests

## Delete compiled Python files
.PHONY: clean
clean:
	find . -type f -name "*.py[co]" -delete
	find . -type d -name "__pycache__" -delete