# Changelog fragments

Each user-facing change gets its own Markdown file in this directory, with any descriptive name (e.g. `lineshuffle-command.md`):

```markdown
---
type: feature
---

Added a `lineshuffle` command to randomize the plotting order of lines
```

`type` is one of:

* `feature`: new features and improvements
* `bugfix`: bug fixes
* `api`: API changes
* `misc`: other changes

Describe what changes for users, in the past tense. Start with plain text rather than a bullet; details such as a list can follow after a blank line. Do not add the PR number or an acknowledgement: both are added automatically at release time.
If a PR builds on an unreleased change, edit the existing fragment instead of adding one: all the PRs will be listed.
Do not rename existing fragments, as their earlier PRs would no longer be listed.

While a release is being prepared on its `release/X.Y.Z` branch, PRs to `master` must add a new fragment rather than edit an existing one, which may already be released.

Fragments are deleted once a release candidate includes them. To change such an entry, edit it directly in `CHANGELOG.md` and add the PR by hand, as a link: `[#123](https://github.com/abey79/vpype/pull/123)` (and `[@user](https://github.com/user)` for a contributor). The PR then needs the `exclude from changelog` label.

A PR needs no fragment if a maintainer sets one of these labels:

* `bug`: the PR title is used as the changelog entry
* `exclude from changelog`: the change is not worth mentioning (CI, refactoring, etc.)
