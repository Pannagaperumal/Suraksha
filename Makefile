.PHONY: install test lint format run e2e

install:
	uv sync --extra dev

test:
	uv run pytest

lint:
	uv run ruff check src tests scripts
	uv run ruff format --check src tests scripts

format:
	uv run ruff check --fix src tests scripts
	uv run ruff format src tests scripts

run:
	docker compose up --build

e2e:
	uv run python scripts/e2e.py
