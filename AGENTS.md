# Agent guidelines

*vpype* is a command-line tool and Python library to create, process, and export vector graphics for pen plotters. See `CONTRIBUTING.md` for the development setup, `RELEASE.md` for the release process, and `.github/pull_request_template.md` for what a PR must cover.

## Layout

- `vpype/`: core library and public API (geometry, document model, SVG/HPGL I/O). Plotter definitions, including their paper configurations, are in `vpype/vpype_config.toml`. Generic page sizes are in `vpype/utils.py`.
- `vpype_cli/`: the CLI, with commands grouped by theme.
- `vpype_viewer/`: the viewer (ModernGL and PySide6). Its dependencies are optional (`all` extra): `vpype` and `vpype_cli` must keep working without them.
- `tests/`: pytest suite, with reference data in `tests/data/`.
- `docs/`: Sphinx documentation, built with warnings treated as errors on Read the Docs.

## Commands

Development tasks are `just` recipes. Run `uv run just --list` to see them, and read the `justfile` for details. When adding or changing a recipe, keep the comment above it accurate: it is the documentation shown by `--list`.

To run the working tree, use `uv run vpype ...`. A bare `vpype` may be a separate, globally installed version.

## Rules

- **Never edit `CHANGELOG.md` for a change.** Add a fragment to `changelog.d/`, or edit the existing one if the change builds on unreleased work. Read `changelog.d/README.md` first.
- **Never push a tag without the maintainer's explicit go-ahead for that version.** It publishes to PyPI, which cannot be undone. See `RELEASE.md`.
- Python files in `vpype*/` and `tests/` must have `from __future__ import annotations` as their first import (enforced by ruff).
- Command docstrings are the user-facing help. New commands must also be added to `docs/reference.rst`.
- After changing dependencies or `requires-python` in `pyproject.toml`, run `uv lock` and commit `uv.lock`.
- Do not regenerate reference images or SVGs (`--store-ref-images`, `--store-ref-svg`) just to make a test pass: the output change must be intended.
- When opening a PR from a fork, keep maintainer edits enabled: do not use `gh pr create --no-maintainer-edit`, and set `maintainer_can_modify` to `true` if you use the API. If the user objects, respect that and mention it in the PR.

## Python versions

`requires-python` has a lower bound only. Do not add an upper bound: it does not protect users, as pip silently installs an old *vpype* release instead, and uv ignores it when installing *vpype* as a package. In the repository, `.python-version` makes uv use the recommended version for development.

CI tests only the oldest supported version and the recommended one. Versions in between are supported but not tested.

### Recommended version

This is the latest version that *vpype* and all its dependencies are tested with. When updating dependencies or preparing a release, check whether a newer stable Python version can be recommended:

1. Run `uv run just check-python 3.X`. It fails if a locked runtime dependency has no wheel for that version. It only covers the current platform: CI has the final say.
2. If it fails, keep the current version and mention which dependency is blocking. Do not work around it by pinning an older dependency.
3. If it passes, propose the bump as a separate PR. Update:
   - `.github/workflows/`: `PRIMARY_PYTHON` and the matrix in `python-lint-tests.yml`, and the versions in `release.yml` and `benchmarks.yml`
   - `.python-version` and `.readthedocs.yml`
   - the classifiers in `pyproject.toml`
   - `README.md`, `docs/install.rst`, and `docs/index.rst`
   - the changelog fragment

### Oldest supported version

Keep it until it gets in the way. Raise it only if **both** conditions are met:

1. It helps the project: for example, a dependency update we want requires it, a newer language feature would clearly simplify the code, or the old version is end-of-life and causes maintenance work. Age alone is not a reason.
2. The three latest stable Python versions remain supported. For example, while 3.15 is the latest, 3.13 must be supported: 3.12 may be dropped, but 3.13 may not.

"Latest" means the latest stable Python release, not the version *vpype* recommends.

When raising it, update `requires-python`, the classifiers, and ruff's `target-version` in `pyproject.toml`, the CI matrix, `README.md`, `docs/install.rst`, and the changelog fragment, then run `uv lock`, `uv run just format`, and `uv run just lint`.
