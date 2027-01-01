### Related

<!-- Issues or PRs this relates to, e.g. "Fixes #123". Write "none" if there are none. -->

### Why

<!-- The problem this solves or the need it addresses. -->

### What

<!-- What changes, from the user's point of view first. Mention anything reviewers should look at closely. For visual changes, a before/after image or an example of the result helps a lot. -->

### Tests

<!-- How this was tested: new or updated tests, and any manual checks (include commands, screenshots for viewer changes). -->

### Checklist

- [ ] `just lint` passes (ruff and mypy)
- [ ] `just test` passes, with tests added/updated as needed
- [ ] Changelog fragment added or edited in `changelog.d/` (not needed with the `bug` or `exclude from changelog` label)
- [ ] Documentation added/updated, if needed:
    - [ ] command docstring and option/argument `help`
    - [ ] new command added to `docs/reference.rst`
    - [ ] `README.md` updated (Feature Overview)
    - [ ] docs build with no error (`just docs-build`)
