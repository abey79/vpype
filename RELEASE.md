# Release process

A release is prepared, tagged, and published from its own branch, which is then merged to `master`. The release PR is where the maintainer and the agent (or whoever does the work) discuss it.

**Pushing a tag publishes to PyPI, and cannot be undone.** An agent must only push a tag after the maintainer's explicit go-ahead for that version (e.g. "ship rc1"). If the branch has changed since, other than for the steps below, ask again.

## 1. Prepare the release branch

1. Check whether a newer Python version can be recommended: `uv run just check-python 3.X` (see [`PYTHON_VERSIONS.md`](PYTHON_VERSIONS.md)). If so, do it in a separate PR first.
2. If the publishing setup has changed since the last release, ask the maintainer to check it. The [trusted publisher on PyPI](https://pypi.org/manage/project/vpype/settings/publishing/) must match the repository, `release.yml`, and the `pypi` environment. Only the maintainer can see this.
3. Run `git fetch origin --tags`, then create the `release/X.Y.Z` branch from `origin/master`. For a patch release, create it from the tag of the release to fix, and cherry-pick the fixes (see [Fixes](#fixes)).
4. Bump the version:
   - release candidate: `uv version --bump rc`
   - final release without a release candidate: `uv version --bump stable`
   - patch release: `uv version --bump patch` (with a release candidate: `uv version --bump patch --bump rc`)
5. Update `CHANGELOG.md` from the fragments in `changelog.d/` (requires the [GitHub CLI](https://cli.github.com)):
   - preview: `uv run just changelog X.Y.Z[rcW] --dry-run`
   - release candidate: `uv run just changelog X.Y.ZrcW` (creates or updates the `X.Y.Z` section)
   - final release: `uv run just changelog X.Y.Z --date YYYY-MM-DD`
   - check the result and fix obvious mistakes; later runs keep manual edits, as long as the PR numbers remain
6. Run `uv run just lint`, `uv run just test`, `uv run just docs-build`, and `uv build`, as problems are easier to fix before the tag is pushed.
7. Commit, push, and open a draft PR to `master` titled `Release X.Y.Z`, with the `exclude from changelog` label.
8. List what the maintainer must check in the PR description, as a task list. Update it for each new release candidate. It contains:
   - always, the changelog: link to the new section of `CHANGELOG.md`, and name the entries that look unclear, incomplete, or wrong
   - anything else that needs a decision or a manual test (e.g. viewer changes, which CI barely covers)

   The maintainer ticks the items once checked, after editing the branch or asking for changes as needed.

## 2. Ship a release candidate

1. Wait for the maintainer to tick the whole list and give the go-ahead, and for CI to pass on the last commit of the branch.
2. Tag that commit with the exact version, and push the tag: `git tag X.Y.ZrcW && git push origin X.Y.ZrcW`
3. Watch the [release workflow](.github/workflows/release.yml). It checks the tag, the changelog, and CI, then waits for the maintainer's approval before publishing to PyPI and creating a GitHub pre-release. An agent must never give this approval, even if its credentials allow it: share the link to the run and wait. Meanwhile, download the artifacts (`gh run download RUN_ID`), and check that the wheel installs and runs: this is the last chance to catch a broken package.
4. Check the published package: `uvx --refresh --from "vpype[all]==X.Y.ZrcW" vpype --version`. PyPI may take a few minutes to list a new version: if it is not found, try again.
5. Report the result on the PR.

If the workflow fails:

- because CI had not finished: re-run the failed jobs once it passes
- because of a temporary problem, such as a network error: re-run the failed jobs (`gh run rerun RUN_ID --failed`). The maintainer must approve the publication again
- for another reason before the PyPI upload: nothing is published, so delete the tag, fix the branch, and ask for a new go-ahead to tag again
- after the PyPI upload: re-run the failed jobs

Once uploaded, a version cannot be replaced. If the package itself is broken, make another release candidate (or patch release).

### Fixes

Fixes go to `master` first, for release candidates and patch releases alike:

1. Open a PR to `master`, with a changelog fragment as usual.
2. Once it is merged, and if the maintainer wants it in the release, `git cherry-pick` its commit onto the release branch and push. Do not use a second PR, as the changelog would credit it instead of the original one.
3. For a release candidate, bump the version and update the changelog again (see step 1), then ship another one.

If a fix only makes sense on the release branch, open the PR there instead.

## 3. Ship the final release

The maintainer decides when the release candidate has been tested enough.

1. After a release candidate, bump the version with `uv version --bump stable`, and set the date with `uv run just changelog X.Y.Z --date YYYY-MM-DD`. This must only set the date: if it adds entries, make another release candidate instead. Without a release candidate, this was already done in step 1.
2. Ship it like a release candidate, with the tag `X.Y.Z`. The GitHub release is created as a draft.
3. The maintainer reviews and publishes the GitHub release.

## 4. Merge back

1. Merge `master` into the release branch if there are conflicts. For a patch release, keep the version of `master`. If a fragment deleted by the release was edited on `master`, keep only what is not released yet.
2. The maintainer merges the PR (tags stay on the release branch, as PRs are squashed).
3. Except for a patch release, start the next version: run `uv version --bump minor --bump alpha`, then commit and push to `master` directly. Add the link to the annotated release notes, if any. This needs no PR, but must not include anything else.
