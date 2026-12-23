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

*vpype* uses [Poetry](https://python-poetry.org) for packaging and dependency management and its [installation](https://python-poetry.org/docs/#installation) is required to prepare the development environment. It can be installed either using an install script, or using pipx. Run this command to use the install script:

```bash
curl -sSL https://install.python-poetry.org | python3 -
```

Run this command for a pipx install:

```bash
pipx install poetry
```

See Poetry's [installation instructions](https://python-poetry.org/docs/#installation) for more information.

You can then download *vpype*, prepare a virtual environment and install all dependencies with a few commands:

```bash
git clone https://github.com/abey79/vpype
cd vpype
poetry install -E all --with docs,dev
```

You can execute *vpype* (which installed in the project's virtual environment managed by Poetry) with the `poetry run` command:

```bash
poetry run vpype --help
```

Alternatively, you can activate the virtual environment and then directly use *vpype*:

```bash
eval $(poetry env activate)
vpype --help
```

Common development tasks are available as [just](https://just.systems) recipes (run `just --list` to see them all).


## Running the tests

You can run tests with the following command:

```bash
poetry run pytest
```


## Formatting and linting

You can format the code and run the linters (ruff and mypy) with the following commands:

```bash
poetry run just format
poetry run just lint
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
