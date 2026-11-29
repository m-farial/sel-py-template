# Project Scripts

The current project layout is described in the [main README](../README.md).

## Development checks

From the project root:

```bash
poetry install
poetry run poe check
poetry run poe coverage
```

`poe check` formats files and applies lint fixes before running mypy. To check
lint without modifying files, use `poetry run poe lint-check`.

## Cache cleanup

```bash
poetry run poe clean
```

This removes pytest, Ruff, and mypy caches and recursively removes
`__pycache__` directories below the current working directory. Review the
script before running it if the checkout contains files you need to preserve.

## Legacy structure generator

`setup_structure.py` creates an older layout and placeholder files with
outdated imports. It is not needed to use the current template; add project
pages under `src/pages/` and tests under `tests/` instead.

Test logs and reports are created under `artifacts/` by default, not `logs/`.
