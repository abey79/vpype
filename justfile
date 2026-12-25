# install a complete dev environment
install:
  uv sync --all-extras --all-groups

# update the lockfile
update-deps:
  uv lock --upgrade

# run the tests, all by default (accepts pytest arguments, e.g. tests/test_files.py)
test *args='':
  uv run pytest {{args}}

# format the code and fix lint errors where possible (ruff)
format:
  uv run ruff format vpype vpype_cli vpype_viewer tests
  uv run ruff check --fix --output-format=full vpype vpype_cli vpype_viewer tests

# check linting, formatting, and types without changing files (ruff, mypy)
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

# delete the documentation build files
docs-clean:
  rm -rf docs/_build docs/api

# assemble the changelog fragments into CHANGELOG.md (use --dry-run to preview)
changelog version *args='':
  uv run python scripts/changelog.py build {{version}} {{args}}

# check that all locked runtime dependencies have a wheel for a Python version (e.g. 3.15), on this platform
check-python version:
  UV_PROJECT_ENVIRONMENT=.venv-check-python uv sync --locked --all-extras --no-default-groups --no-install-project --no-build --dry-run --python {{version}}
