# Agent guidelines

*vpype* is a command-line tool and Python library to create, process, and export vector graphics for pen plotters. See `CONTRIBUTING.md` for the development setup, `RELEASE.md` for the release process, and `.github/pull_request_template.md` for what a PR must cover.

## Layout

- `vpype/`: core library and public API (geometry, document model, SVG/HPGL I/O). Plotter definitions, including their paper configurations, are in `vpype/vpype_config.toml`. Generic page sizes are in `vpype/utils.py`.
- `vpype_cli/`: the CLI, with commands grouped by theme.
- `vpype_viewer/`: the viewer (ModernGL and PySide6). Its dependencies are optional (`all` extra): `vpype` and `vpype_cli` must keep working without them.
- `tests/`: pytest suite, with reference data in `tests/data/`.
- `skills/`: agent skills for *vpype* users, not for working on this repository. `create-vpype-plugin` relies on the [plug-in template](https://github.com/abey79/cookiecutter-vpype-plugin).
- `docs/`: Sphinx documentation, built with warnings treated as errors on Read the Docs.

## Commands

Development tasks are `just` recipes. Run `uv run just --list` to see them, and read the `justfile` for details. When adding or changing a recipe, keep the comment above it accurate: it is the documentation shown by `--list`.

To run the working tree, use `uv run vpype ...`. A bare `vpype` may be a separate, globally installed version.

## Rules

- **Never edit `CHANGELOG.md` for a change.** Add a fragment to `changelog.d/`, or edit the existing one if the change builds on unreleased work. Read `changelog.d/README.md` first: it also covers changes that can affect existing scripts, and illustrations for new features.
- **Never push a tag without the maintainer's explicit go-ahead for that version.** It publishes to PyPI, which cannot be undone. See `RELEASE.md`.
- Python files in `vpype*/` and `tests/` must have `from __future__ import annotations` as their first import (enforced by ruff).
- Command docstrings are the user-facing help.
- When changing the API used by plug-ins (command decorators, parameter types, `LineCollection`, `Document`) or the supported Python versions, check whether `docs/plugins.rst`, `skills/create-vpype-plugin/`, and the plug-in template need an update. The template is in a separate repository: mention the needed change in the PR.
- After changing dependencies or `requires-python` in `pyproject.toml`, run `uv lock` and commit `uv.lock`.
- Do not regenerate reference images or SVGs (`--store-ref-images`, `--store-ref-svg`) just to make a test pass: the output change must be intended.
- When opening a PR from a fork, keep maintainer edits enabled: do not use `gh pr create --no-maintainer-edit`, and set `maintainer_can_modify` to `true` if you use the API. If the user objects, respect that and mention it in the PR.

## Before opening a PR

- Install all dependencies with `uv sync --all-extras --all-groups`, then run `uv run just lint` and `uv run just test`. If you could not run something, say what and why in the PR.
- Set `QT_QPA_PLATFORM=offscreen` and `MPLBACKEND=Agg` when running the tests, so that they do not open windows. If the viewer tests cannot render on your machine, use `uv run pytest -m "not requires_gl"`.
- If the change affects the viewer or its tests, run `uv run just snapshots` (requires Docker). `just test` renders the snapshot tests but skips the comparison. See "Viewer snapshots" in `CONTRIBUTING.md` to create references, with or without Docker.
- For a bug fix, add a regression test and check that it fails without the fix.
- For geometry changes, test the exact resulting coordinates, not only counts or sizes. Cover the relevant edge cases: empty layers, zero-length lines (dots), closed paths, repeated points, points exactly on a boundary, and combinations with the command's other options.
- If you change a command's help, update its snapshot with `uv run pytest tests/test_commands.py --snapshot-update`, and check that no other snapshot changed.
- Export new commands in their module's `__all__`, and add them to `docs/reference.rst` and to the Feature Overview in `README.md`.
- Reread the full diff. Remove unrelated changes, and check that comments, docstrings, and the changelog fragment match the final code.
- If the change affects what is drawn or displayed, consider illustrating it in the PR description, e.g. with a before/after image for a fix or an example of the result for a feature. Do not add the image to the PR's commits.
- Fill in the PR template, and make sure the description matches the final code, including option names. Use "Fixes #123" only if the PR fully resolves the issue.

## Python versions

Read [`PYTHON_VERSIONS.md`](PYTHON_VERSIONS.md) before changing `requires-python`, the recommended Python version, or the Python versions in CI, before updating dependencies, and when preparing a release. Skip it otherwise.
