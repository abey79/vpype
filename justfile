# install a complete dev environment
install:
  uv sync --all-extras --all-groups

# update the lockfile
update-deps:
  uv lock --upgrade

# run all tests
test *args='':
  uv run pytest {{args}}

format:
  uv run ruff format vpype vpype_cli vpype_viewer tests
  uv run ruff check --fix --output-format=full vpype vpype_cli vpype_viewer tests

lint:
  uv run ruff check --output-format=full vpype vpype_cli vpype_viewer tests
  uv run ruff format --check vpype vpype_cli vpype_viewer tests
  uv run mypy

# run previously failed tests
test-failed:
  uv run pytest --last-failed

# build the documentation
docs-build:
  uv run --group docs sphinx-build -b html docs docs/_build

# run a live server for the documentation
docs-live:
  uv run --group docs sphinx-autobuild docs docs/_build/html/

# clean the documentations build file
docs-clean:
  rm -rf docs/_build docs/api

# assemble the changelog fragments into CHANGELOG.md (use --dry-run to preview)
changelog version *args='':
  uv run python scripts/changelog.py build {{version}} {{args}}
