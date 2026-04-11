# Repository Guidelines

## Project Structure & Module Organization
Core package code lives in `src/codhc/`. `cli.py` handles argv/stdin entrypoints, and `hook_runner.py` contains the hook execution logic. Tests live in `tests/`, currently centered on CLI behavior in `tests/test_cli.py`. Supporting documentation is under `docs/`, including hook semantics in `docs/HOOKS.md` and design notes in `docs/DESIGN_DOC.md`.

Keep new modules small and single-purpose. When adding behavior, prefer extending `src/codhc/` over introducing parallel utility trees.

## Build, Test, and Development Commands
Use the project tooling defined in `justfile` and `pyproject.toml`.

- `uv sync --group dev`: install runtime and development dependencies.
- `just format`: run `ruff format`.
- `just lint`: run `ruff check --fix`.
- `just type`: run `ty check`.
- `just test`: run `pytest -v -s --cov=src tests`.
- `just all`: run the full local quality gate.
- `uvx --from . codhc uv run ruff check --fix`: exercise the CLI from the local checkout.

## Coding Style & Naming Conventions
Target Python 3.12+ and keep code straightforward. Ruff enforces a `120` character line length and single-line imports via isort settings. Use type annotations for production code; the lint profile enables annotation checks broadly. Follow existing naming patterns: snake_case for functions and modules, PascalCase for dataclasses, and clear verb-based helper names such as `run_hook_command`.

Prefer narrow functions over abstraction layers. This repository is intentionally a thin hook adapter, not a framework.

## Testing Guidelines
Write tests with `pytest`. Name files `test_*.py` and test functions `test_<behavior>()`. Cover both success and failure flows, especially stdout/stderr contracts and malformed stdin cases. Keep tests near the public behavior they verify; for new CLI features, extend `tests/test_cli.py` unless a new test module is clearer.

## Commit & Pull Request Guidelines
Recent history favors short, imperative commits such as `fix: correct command prefix in hooks.json` and release/version commits like `Bump version: 0.0.3 → 0.0.4`. Use focused commits with one purpose. In pull requests, include a brief summary, note any hook-behavior changes, list validation run locally (`just all`, targeted tests), and attach sample hook JSON or terminal output when behavior changes are user-visible.

## Scope & Safety Notes
Do not add shell parsing, policy layers, or extra hook orchestration without a concrete repository need. Preserve the current contract: `stdout` for hook JSON, `stderr` for command output, and minimal command wrapping.
