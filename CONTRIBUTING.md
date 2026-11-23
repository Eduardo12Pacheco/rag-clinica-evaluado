# Contributing

Thanks for your interest in this project. It is a portfolio repository, but it
follows the same discipline as production code.

## Development setup

```bash
uv sync --all-extras --group dev
uv run pre-commit install
```

The project targets Python 3.12 and uses `uv` for dependency management. The
lockfile is committed: run `uv lock` after changing `pyproject.toml` and commit
the result.

## Quality gate

Before opening a pull request, run:

```bash
uv run ruff check .
uv run ruff format --check .
uv run mypy --strict src
uv run lint-imports
uv lock --check
uv run pytest -m "not e2e and not docker and not model" -q
```

Tests follow test-first development (RED → GREEN → refactor). Do not weaken or
skip a test to make the suite pass.

## Commits

Use Conventional Commits in English, for example `feat(retrieval): add hybrid
search` or `test(access): add clearance property test`. Keep commits small
(roughly 400 changed lines) and self-contained. Do not add AI attribution
trailers.

## Code and language conventions

- Code, identifiers, comments, commit messages, CLI help and log messages are
  in English.
- UI strings and agent conversations are in Spanish (Ecuador), centralized in
  `ui/src/i18n/es-EC.ts`.
- `README.md` and `docs/` are Spanish-first; `README.en.md` mirrors the README
  in English.

## Security

Please report security issues privately as described in `SECURITY.md` instead
of opening a public issue.
