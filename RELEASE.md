# Release process

1. Check whether a newer Python version can be recommended: `uv run just check-python 3.X` (see [`AGENTS.md`](AGENTS.md#python-versions))
2. Commit a version bump
   - release candidate: `uv version --bump rc`
   - final release: `uv version --bump stable`
   - patch release: `uv version --bump patch`
   - update `CHANGELOG.md` from the fragments in `changelog.d/` (requires the [GitHub CLI](https://cli.github.com))
     - preview: `uv run just changelog X.Y.Z[rcW] --dry-run`
     - release candidate: `uv run just changelog X.Y.ZrcW` (creates or updates the `X.Y.Z` section)
     - final release: `uv run just changelog X.Y.Z --date YYYY-MM-DD` (after an RC, this must only set the date: if it adds entries, make another RC instead)
     - review and edit the result (must be clean as it is included in the release docs); later runs keep manual edits, as long as the PR numbers remain
     - if the release commit goes through a PR, set the `exclude from changelog` label
3. Check CI ok
4. Tag the commit with `X.Y.Z[aW]` (e.g. `1.2.0a1`) and push tag to `origin`
5. Edit & publish GH release
6. Check PyPI is ok
7. Commit a version bump
   - `uv version --bump minor --bump alpha`
   - link to annotated release notes (if any)
