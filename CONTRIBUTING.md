# Contributing

## How can you help?

Contributions are most welcome and there are many ways you can help regardless of your fluency with software development:

* First and foremost, do provide feedback on what you do with *vpype* and how you do it, either on the [DrawingBots Discord server](https://discordapp.com/invite/XHP3dBg) or by filling an [issue](https://github.com/abey79/vpype/issues). This knowledge is critically important to improve *vpype*.
* Write an [issue](https://github.com/abey79/vpype/issues) for any problem or friction point you encounter during the installation or use of *vpype* or for any feature you feel is missing.
* Make the present documentation better by fixing typos and improve the quality of the text (English is *not* the main author's native language). [This issue](https://github.com/abey79/vpype/issues/400) maintains a list of possible improvements.
* Write cookbook recipes for new workflows.
* Improving the test coverage and contributing to CI/CD aspects is welcome — and a good way to become familiar with the code.
* Improve existing features or contribute entirely new ones with a [pull request](https://github.com/abey79/vpype/pulls). If you plan on creating new commands, consider making a [plugin](https://vpype.readthedocs.io/en/latest/plugins.html) first — it will be easy to integrate it into *vpype*'s codebase later on if it makes sense.

Development guidelines:

* Write tests for your code (this project uses [pytest](https://docs.pytest.org/)).
* Use [ruff](https://docs.astral.sh/ruff/) for code formatting and linting (see *Formatting and linting* below).


## Development environment

*vpype* uses [uv](https://docs.astral.sh/uv/) for packaging and dependency management. See its [installation instructions](https://docs.astral.sh/uv/getting-started/installation/). uv also downloads a suitable version of Python if needed.

You can then download *vpype*, prepare a virtual environment and install all dependencies with a few commands:

```bash
git clone https://github.com/abey79/vpype
cd vpype
uv sync --all-extras --all-groups
```

You can execute *vpype* (which is installed in the project's virtual environment managed by uv) with the `uv run` command:

```bash
uv run vpype --help
```

Alternatively, you can activate the virtual environment and then directly use *vpype*:

```bash
source .venv/bin/activate  # on Windows: .venv\Scripts\activate
vpype --help
```

Common development tasks are available as [just](https://just.systems) recipes (run `uv run just --list` to see them all).


## Running the tests

You can run tests with the following command:

```bash
uv run pytest
```

### Viewer snapshots

Some tests compare images rendered by the viewer with references stored in `tests/data/baseline/`. GPUs render differently, so a plain `pytest` run renders these images but reports the tests as skipped. The comparison uses a software renderer, in a [Docker](https://www.docker.com) container:

```bash
uv run just snapshots
```

To add such a test, pass the image to the `assert_image_similarity` fixture. Then create its reference, look at it, and commit it:

```bash
uv run just snapshots --store-ref-images -k test_my_new_test
```

The same command updates the references that no longer match. Only do this if the change is intended.

If you do not have Docker, open a pull request without the references. The `snapshots` CI job then fails (a maintainer may first have to approve the CI run), and its `snapshots` artifact contains the new and changed images. Save them with the following command, which requires the [GitHub CLI](https://cli.github.com). `RUN_ID` is the number in the URL of the CI run:

```bash
uv run just download-snapshots RUN_ID
```


## Formatting and linting

You can format the code and run the linters (ruff and mypy) with the following commands:

```bash
uv run just format
uv run just lint
```


## Changelog

Do not edit `CHANGELOG.md` directly. Instead, describe your change in a new file in the `changelog.d` directory, for example `changelog.d/lineshuffle-command.md`:

```markdown
---
type: feature
---

Added a `lineshuffle` command to randomize the plotting order of lines
```

The type is one of `feature`, `bugfix`, `api`, or `misc`. The PR number and contributor acknowledgement are added automatically at release time. See [`changelog.d/README.md`](https://github.com/abey79/vpype/blob/master/changelog.d/README.md) for details, including the labels that maintainers can set when no fragment is needed, and how to change an entry during the release candidate phase.

Maintainers assemble the fragments into `CHANGELOG.md` when making a release (see [`RELEASE.md`](https://github.com/abey79/vpype/blob/master/RELEASE.md)).


## Opening a pull request

When you open a pull request from your fork, please keep "Allow edits and access to secrets by maintainers" ticked, so that maintainers can push small fixes to your branch.

GitHub mentions secrets because your fork contains GitHub Actions workflows: someone who can edit them could potentially read secrets that you added to the fork, or access its other branches. If you are not comfortable with that, untick the box and mention it in the pull request.
