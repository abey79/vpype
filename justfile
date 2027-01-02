# install a complete dev environment
install:
  uv sync --all-extras --all-groups

# update the lockfile
update-deps:
  uv lock --upgrade

# run the tests, all by default (accepts pytest arguments, e.g. tests/test_files.py)
test *args='':
  uv run pytest {{args}}

# compare the viewer images with their references, using a software renderer in Docker (--store-ref-images saves the new and changed ones)
[positional-arguments]
snapshots *args='':
  docker build --tag vpype-snapshots --file tests/Dockerfile .
  docker run --rm --user "$(id -u):$(id -g)" --volume "{{justfile_directory()}}:/src" vpype-snapshots --snapshots -rs "$@"

# save the new and changed viewer references from a failed CI run, as an alternative to Docker (requires the GitHub CLI)
download-snapshots run_id:
  dir=$(mktemp -d) && gh run download {{run_id}} --repo abey79/vpype --name snapshots --dir "$dir" && cp "$dir"/*.png tests/data/baseline/

# fix lint errors where possible and format the code (ruff)
format:
  uv run ruff check --fix --output-format=full vpype vpype_cli vpype_viewer tests scripts
  uv run ruff format vpype vpype_cli vpype_viewer tests scripts

# check linting, formatting, and types without changing files (ruff, mypy)
lint:
  uv run ruff check --output-format=full vpype vpype_cli vpype_viewer tests scripts
  uv run ruff format --check vpype vpype_cli vpype_viewer tests scripts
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

# draw the illustration of a changelog entry from two pipelines (see changelog.d/README.md)
[positional-arguments]
changelog-image output before after *args='':
  uv run python scripts/changelog_image.py "$@"

# check that all locked runtime dependencies have a wheel for a Python version (e.g. 3.15), on this platform
check-python version:
  UV_PROJECT_ENVIRONMENT=.venv-check-python uv sync --locked --all-extras --no-default-groups --no-install-project --no-build --dry-run --python {{version}}
