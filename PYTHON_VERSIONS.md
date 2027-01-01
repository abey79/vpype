# Python versions

`requires-python` has a lower bound only. Do not add an upper bound: it does not protect users, as pip silently installs an old *vpype* release instead, and uv ignores it when installing *vpype* as a package. In the repository, `.python-version` makes uv use the recommended version for development.

CI tests only the oldest supported version and the recommended one. Versions in between are supported but not tested.

## Recommended version

This is the latest version that *vpype* and all its dependencies are tested with. When updating dependencies or preparing a release, check whether a newer stable Python version can be recommended:

1. Run `uv run just check-python 3.X`. It fails if a locked runtime dependency has no wheel for that version. It only covers the current platform: CI has the final say.
2. If it fails, keep the current version and mention which dependency is blocking. Do not work around it by pinning an older dependency.
3. If it passes, propose the bump as a separate PR. Update:
   - `.github/workflows/`: `PRIMARY_PYTHON` and the matrix in `python-lint-tests.yml`, and the versions in `release.yml` and `benchmarks.yml`
   - `.python-version` and `.readthedocs.yml`
   - the classifiers in `pyproject.toml`
   - `README.md`, `docs/install.rst`, and `docs/index.rst`
   - the changelog fragment

## Oldest supported version

Keep it until it gets in the way. Raise it only if **both** conditions are met:

1. It helps the project: for example, a dependency update we want requires it, a newer language feature would clearly simplify the code, or the old version is end-of-life and causes maintenance work. Age alone is not a reason.
2. The three latest stable Python versions remain supported. For example, while 3.15 is the latest, 3.13 must be supported: 3.12 may be dropped, but 3.13 may not.

"Latest" means the latest stable Python release, not the version *vpype* recommends.

When raising it, update `requires-python`, the classifiers, and ruff's `target-version` in `pyproject.toml`, the CI matrix, `README.md`, `docs/install.rst`, and the changelog fragment, then run `uv lock`, `uv run just format`, and `uv run just lint`.
