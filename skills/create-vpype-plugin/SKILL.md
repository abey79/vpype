---
name: create-vpype-plugin
description: Create a new vpype plug-in, i.e. a GitHub repository with one or more custom vpype commands, tests, and CI. Use when the user wants to write, scaffold, or publish a vpype plug-in, or to package pen plotter code (generative art, geometry processing, import/export) as a vpype command.
---

# Create a vpype plug-in

[*vpype*](https://github.com/abey79/vpype) is a command-line tool to create, process, and export vector graphics for pen plotters. Plug-ins are Python packages which add commands to it.

The result must be a repository based on the [official template](https://github.com/abey79/cookiecutter-vpype-plugin), with a working command, meaningful tests, and passing checks. Do not write the project structure by hand or copy it from an existing plug-in: many of them predate the current practices.

Requirements: [uv](https://docs.astral.sh/uv/), git, and, to publish on GitHub, an authenticated [`gh`](https://cli.github.com). If one is missing, ask the user before installing it.

## 1. Define the command

Check that a plug-in is needed:

- Built-in commands: `uvx vpype --help`, then `uvx vpype COMMAND --help`. Commands are chained, so a combination of them may do the job.
- Existing plug-ins: see the [list](https://github.com/abey79/vpype#plug-ins).

If something suitable exists, tell the user before going further.

Then settle what the command does, its name, and its main options. If the project will be on GitHub, also settle the repository's owner (user or organization) and name, as they are written in the project's files. Ask only about what you cannot reasonably decide yourself. The command must not have the name of a built-in command, which it would replace.

## 2. Generate the project

Run this from the directory which should contain the project, with the user's details:

```bash
uvx cookiecutter gh:abey79/cookiecutter-vpype-plugin --no-input \
    project_name="vpype-wobble" \
    command_name="wobble" \
    project_description="Add a hand-drawn wobble to lines" \
    author_name="Jane Doe" \
    author_github_id="janedoe"
```

Name the project `vpype-SOMETHING`, unless the user prefers otherwise. `author_github_id` is the owner of the repository. Values must fit on one line, without double quotes or backslashes. Add `publish_to_pypi=yes` only if the user wants to publish on PyPI: plug-ins can be installed directly from GitHub.

Check that the untouched project works, and commit it, so that your own changes are easy to review:

```bash
cd vpype-wobble
git init -b main
uv sync
uv run just check
git add .
git commit -m "Create project from template"
```

## 3. Implement the command

**Read the `AGENTS.md` of the generated project first.** It covers the *vpype* API, conventions, and development commands.

Replace the example command and its tests with the real ones. Update `README.md` with a description, usage examples, and preferably an image of the result.

Before going further:

- `uv run just check` passes. Fix the cause of failures instead of disabling checks.
- The command works in a real pipeline, e.g. `uv run vpype random -n 20 -a 10cm 10cm wobble layout a5 write output/result.svg` (create `output/` first, it is ignored by git).
- You have looked at the result, by rendering the SVG to an image as explained in `AGENTS.md`. Passing tests do not show that a drawing looks right.
- Nothing is left of the example command.

Then commit.

## 4. Publish on GitHub

Ask the user to confirm the repository's owner, name, and visibility, unless they already specified them. If the owner or name changed since step 2, update the URLs in the project. Then, with `--public` or `--private`:

```bash
gh repo create OWNER/vpype-wobble --VISIBILITY --source . --push --description "Add a hand-drawn wobble to lines"
```

Wait for the CI to complete, and fix failures:

```bash
gh run list --limit 1 --json databaseId --jq '.[0].databaseId'  # retry if empty
gh run watch RUN_ID --exit-status
```

Never publish to PyPI or push a version tag without the user's explicit go-ahead: a release cannot be undone.

## 5. Hand over

Tell the user how to try the command from the project (`uv run vpype ...`), and how to install it along with *vpype*:

```bash
uv tool install --python 3.X "vpype[all]" --with git+https://github.com/OWNER/vpype-wobble
```

Replace `3.X` with the version in the project's `.python-version`, which the plug-in is tested with.

**This command removes the plug-ins which are not listed.** If you run it for the user, first run `uv tool list --show-with`, and add a `--with` option for each plug-in already installed.

If the plug-in is public and may be useful to others, suggest adding it to the list in *vpype*'s `README.md` with a pull request.
