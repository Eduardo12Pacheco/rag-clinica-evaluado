## What changed

Describe the change and the task/spec it implements.

## Why

Context and motivation. Link issues when applicable.

## Checklist

- [ ] Tests were written first (RED) and the suite is green.
- [ ] `uv run ruff check . && uv run ruff format --check .` passes.
- [ ] `uv run mypy --strict src` passes.
- [ ] `uv run lint-imports` passes.
- [ ] `uv lock --check` passes.
- [ ] `uv run pytest -m "not e2e and not docker and not model" -q` passes.
- [ ] Documentation updated when behaviour or configuration changed.
- [ ] No secrets, real personal data or absolute home paths were added.

## Screenshots / recordings

Only for UI changes. Light and dark when relevant.
