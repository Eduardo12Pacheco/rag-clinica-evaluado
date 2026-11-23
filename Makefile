.PHONY: install sync lock lint format typecheck imports test gate build clean

install:
	uv sync --all-extras --group dev

sync:
	uv sync --all-extras --group dev

lock:
	uv lock --check

lint:
	uv run ruff check .
	uv run ruff format --check .

format:
	uv run ruff format .
	uv run ruff check . --fix

typecheck:
	uv run mypy --strict src

imports:
	uv run lint-imports

test:
	uv run pytest -m "not e2e and not docker and not model" -q

gate: lint typecheck imports lock test

build:
	uv build

clean:
	rm -rf dist build .coverage .pytest_cache .mypy_cache .ruff_cache
