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

## Changes that can affect existing scripts

If existing scripts, pipelines, or plug-ins may fail or give a different result, add a `breaking` line to the frontmatter. Say what changes and how to adapt, on a single line:

```markdown
---
type: feature
breaking: `stat` displays lengths in metric units instead of pixels. Use `stat --unit px` to keep pixels.
---
```

These lines are listed in a "Check your scripts" section at the top of the release notes, in addition to the normal entry.

## Illustrations

A new feature that changes what is drawn is easier to understand with a small illustration. Keep it simple, as it must not break the flow of the release notes: one or two basic shapes, no text, and only what the change is about.

1. Draw it with `just changelog-image`, which takes the pipelines for the original (gray) and the result (red), and takes care of the size and style:

   ```bash
   uv run just changelog-image card.png "rect 0 0 3cm 2cm" "rect 0 0 3cm 2cm roundcorners 5mm" --overlay
   ```

   Without `--overlay`, both are side by side. Use `--points` to show the points of the paths, or `--colors` to tell lines apart. To show an earlier behavior, save its output to an SVG, and use `read before.svg`.
2. Upload it to GitHub by adding it to the PR, e.g. by pasting it into the description, or with `gh pr comment --attach card.png`. Do not commit it.
3. Add its URL and a description for people who cannot see it to the frontmatter:

   ```markdown
   ---
   type: feature
   image: https://github.com/user-attachments/assets/095b1302-5985-4485-b7f5-6bebc760096b
   image-alt: A star and a zigzag with their corners rounded
   ---
   ```

## During a release

While a release is being prepared on its `release/X.Y.Z` branch, PRs to `master` must add a new fragment rather than edit an existing one, which may already be released.

Fragments are deleted once a release candidate includes them. To change such an entry, edit it directly in `CHANGELOG.md` and add the PR by hand, as a link: `[#123](https://github.com/abey79/vpype/pull/123)` (and `[@user](https://github.com/user)` for a contributor). The PR then needs the `exclude from changelog` label.

## PRs without a fragment

A PR needs no fragment if a maintainer sets one of these labels:

* `bug`: the PR title is used as the changelog entry
* `exclude from changelog`: the change is not worth mentioning (CI, refactoring, etc.)
