"""Tests for `scripts/changelog.py`."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image

SCRIPT = Path(__file__).parent.parent / "scripts" / "changelog.py"

CHANGELOG = """\
# Change log

## 1.1.0

Release date: UNRELEASED

### Bug fixes

* Fixed an old bug (#2, thanks to @alice)


## 1.0.0

Release date: 2025-01-01

### Bug fixes

* Fixed something
"""


IMAGE = "https://github.com/user-attachments/assets/095b1302-5985-4485-b7f5-6bebc760096b"


def pr_link(number):
    return f"[#{number}](https://github.com/abey79/vpype/pull/{number})"


def user_link(login):
    return f"[@{login}](https://github.com/{login})"


@pytest.fixture
def changelog(tmp_path, monkeypatch):
    """The script as a module, operating on a temporary repository tagged `1.0.0`."""
    spec = importlib.util.spec_from_file_location("changelog_script", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, module)
    spec.loader.exec_module(module)

    monkeypatch.setattr(module, "ROOT", tmp_path)
    monkeypatch.setattr(module, "FRAGMENT_DIR", tmp_path / "changelog.d")
    monkeypatch.setattr(module, "CHANGELOG", tmp_path / "CHANGELOG.md")
    (tmp_path / "changelog.d").mkdir()
    (tmp_path / "CHANGELOG.md").write_text(CHANGELOG, encoding="utf-8")

    git(tmp_path, "init", "-q")
    commit(tmp_path, "Initial commit")
    git(tmp_path, "tag", "1.0.0")
    return module


def git(root, *args):
    config = ["-c", "user.name=test", "-c", "user.email=test@example.com"]
    config += ["-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false"]
    subprocess.run(["git", *config, *args], cwd=root, check=True, capture_output=True)


def commit(root, subject):
    git(root, "add", "-A")
    git(root, "commit", "-q", "--allow-empty", "-m", subject)


def write_fragment(root, name, type_, text):
    path = root / "changelog.d" / name
    path.write_text(f"---\ntype: {type_}\n---\n\n{text}\n", encoding="utf-8")


def test_build(changelog, tmp_path, monkeypatch):
    commit(tmp_path, "Fix an old bug (#2)")
    write_fragment(tmp_path, "foo.md", "feature", "Added `foo`")
    commit(tmp_path, "Add foo (#3)")
    git(tmp_path, "tag", "1.1.0rc1")  # pre-releases must not hide earlier PRs
    commit(tmp_path, "Fix crash (#4)")
    write_fragment(tmp_path, "foo.md", "feature", "Added `foo`\n\n* nested")
    commit(tmp_path, "Improve foo (#5)")
    write_fragment(tmp_path, "api.md", "api", "Changed\nthe API")
    commit(tmp_path, "Change the API (#6)")
    commit(tmp_path, "Refactor (#7)")
    commit(tmp_path, "Fix CI (#8)")
    write_fragment(tmp_path, "api.md", "api", "Changed\nthe public API")
    commit(tmp_path, "Fix typo (#9)")

    def pr(number, title, author, *labels):
        return changelog.PullRequest(number, title, set(labels), author)

    prs = [
        pr(2, "Fix an old bug", "alice", "bug"),  # already in the changelog
        pr(3, "Add foo", "alice"),
        pr(4, "Fix crash", "bob", "bug"),
        pr(5, "Improve foo", "bob"),
        pr(6, "Change the API", None),
        pr(7, "Refactor", "alice", "exclude from changelog"),
        pr(8, "Fix CI", "alice", "bug", "exclude from changelog"),
        pr(9, "Fix typo", "alice", "exclude from changelog"),
    ]
    monkeypatch.setattr(changelog, "fetch_merged_prs", lambda _: {p.number: p for p in prs})
    monkeypatch.setattr(
        sys, "argv", ["changelog.py", "build", "1.1.0", "--date", "2025-02-01"]
    )

    assert changelog.main() == 0
    assert list((tmp_path / "changelog.d").iterdir()) == []
    old_release = CHANGELOG[CHANGELOG.index("## 1.0.0") :]
    alice, bob = user_link("alice"), user_link("bob")
    assert (tmp_path / "CHANGELOG.md").read_text(encoding="utf-8") == (
        f"""\
# Change log

## 1.1.0

Release date: 2025-02-01

### New features and improvements

* Added `foo` ({pr_link(3)}, {pr_link(5)}, thanks to {alice} and {bob})

  * nested

### Bug fixes

* Fixed an old bug (#2, thanks to @alice)
* Fix crash ({pr_link(4)}, thanks to {bob})

### API changes

* Changed the public API ({pr_link(6)})


"""
        + old_release
    )


def test_build_during_release_candidates(changelog, tmp_path, monkeypatch):
    prs = {}
    monkeypatch.setattr(changelog, "fetch_merged_prs", lambda _: prs)

    def merge_pr(number, title, author, *labels):
        prs[number] = changelog.PullRequest(number, title, set(labels), author)
        commit(tmp_path, f"{title} (#{number})")

    def build(version, *args):
        monkeypatch.setattr(sys, "argv", ["changelog.py", "build", version, *args])
        assert changelog.main() == 0
        text = (tmp_path / "CHANGELOG.md").read_text(encoding="utf-8")
        return text[text.index("## 1.2.0") : text.index("## 1.1.0")].rstrip()

    write_fragment(tmp_path, "foo.md", "feature", "Added `foo`")
    merge_pr(3, "Add foo", "alice")
    merge_pr(4, "Fix crash", "bob", "bug")
    rc1 = f"""\
## 1.2.0

Release date: UNRELEASED

### New features and improvements

* Added `foo` ({pr_link(3)}, thanks to {user_link("alice")})

### Bug fixes

* Fix crash ({pr_link(4)}, thanks to {user_link("bob")})"""
    assert build("1.2.0rc1") == rc1
    merge_pr(5, "Prepare 1.2.0rc1", None)
    git(tmp_path, "tag", "1.2.0rc1")

    # reusing the name of a consumed fragment must not bring back its PRs
    write_fragment(tmp_path, "foo.md", "feature", "Added `--bar` to `foo`")
    merge_pr(6, "Add bar", "carol")
    merge_pr(7, "Fix hang", None, "bug")
    foo = f"* Added `foo` ({pr_link(3)}, thanks to {user_link('alice')})"
    bar = f"* Added `--bar` to `foo` ({pr_link(6)}, thanks to {user_link('carol')})"
    rc2 = rc1.replace(foo, f"{foo}\n{bar}") + f"\n* Fix hang ({pr_link(7)})"
    assert build("1.2.0rc2", "--date", "2025-03-01") == rc2.replace("UNRELEASED", "2025-03-01")
    merge_pr(8, "Prepare 1.2.0rc2", None)

    # final release: nothing new, only the date changes
    assert build("1.2.0", "--date", "2025-03-08") == rc2.replace("UNRELEASED", "2025-03-08")


def test_build_creates_missing_section(changelog):
    entry = changelog.Entry(type="misc", text="Changed", order=0, prs=[8])
    text, section = changelog.merge_into_changelog(CHANGELOG, "1.2.0", [entry], None)
    assert section == (
        "## 1.2.0\n\nRelease date: UNRELEASED\n\n### Other changes\n\n"
        f"* Changed ({pr_link(8)})\n"
    )
    assert text == CHANGELOG.replace("## 1.1.0", section + "\n\n## 1.1.0")


def test_build_image_and_breaking(changelog, tmp_path, monkeypatch):
    """Illustrations follow the references, and breaking notes are listed first."""

    def write(name, frontmatter, text):
        content = f"---\ntype: feature\n{frontmatter}\n---\n\n{text}\n"
        (tmp_path / "changelog.d" / name).write_text(content, encoding="utf-8")

    def build(version):
        prs = {n: changelog.PullRequest(n, f"PR {n}", set(), "alice") for n in (3, 4)}
        monkeypatch.setattr(changelog, "fetch_merged_prs", lambda _: prs)
        monkeypatch.setattr(sys, "argv", ["changelog.py", "build", version])
        assert changelog.main() == 0
        text = (tmp_path / "CHANGELOG.md").read_text(encoding="utf-8")
        commit(tmp_path, f"Prepare {version}")
        return text[text.index("## 1.2.0") : text.index("## 1.1.0")].rstrip()

    alice = user_link("alice")
    write(
        "foo.md",
        f'image: {IMAGE}\nimage-alt: A "star" & a square\nbreaking: `foo` is #1: use `--bar`.',
        "Added `foo`\n\n* nested",
    )
    commit(tmp_path, "Add foo (#3)")
    rc1 = f"""\
## 1.2.0

Release date: UNRELEASED

### Check your scripts

Some of the changes below can affect existing scripts and pipelines:

* `foo` is #1: use `--bar`. ({pr_link(3)})

### New features and improvements

* Added `foo` ({pr_link(3)}, thanks to {alice})<br><img src="{IMAGE}" width="300" \
alt="A &quot;star&quot; &amp; a square">

  * nested"""
    assert build("1.2.0rc1") == rc1

    # a later release candidate adds to the list
    write("baz.md", "breaking: `baz` is removed.", "Removed `baz`")
    commit(tmp_path, "Remove baz (#4)")
    first = f"use `--bar`. ({pr_link(3)})"
    rc2 = rc1.replace(first, f"{first}\n* `baz` is removed. ({pr_link(4)})")
    assert build("1.2.0rc2") == f"{rc2}\n* Removed `baz` ({pr_link(4)}, thanks to {alice})"


def test_build_reports_missing_prs(changelog, tmp_path, monkeypatch, capsys):
    """PRs without a fragment or a label are reported, unless they are already listed."""
    labels = {2: [], 3: [], 4: ["bug"], 5: ["exclude from changelog"]}
    labels |= {6: ["dependencies"], 7: []}
    write_fragment(tmp_path, "foo.md", "feature", "Added `foo`")
    for n in (*labels, 8):
        commit(tmp_path, f"PR {n} (#{n})")  # the fragment is part of #2
    prs = {n: changelog.PullRequest(n, f"PR {n}", set(ls), None) for n, ls in labels.items()}
    monkeypatch.setattr(changelog, "fetch_merged_prs", lambda _: prs)
    fragments = [changelog.parse_fragment(p) for p in changelog.fragment_paths()]
    changelog.collect_entries(fragments, CHANGELOG.replace("#2", "#3"), "1.1.0")
    assert capsys.readouterr().err.splitlines() == [
        "warning: #8 not found on GitHub, check if it needs an entry: PR 8 (#8)",
        "warning: #7 has no fragment or label: PR 7",
    ]


@pytest.mark.parametrize("ref", ["#4", pr_link(4)])
def test_build_recognizes_listed_prs(changelog, tmp_path, monkeypatch, ref):
    """PRs are listed once, whether the changelog has their plain number or a link."""
    text = CHANGELOG.replace("#2", ref)
    (tmp_path / "CHANGELOG.md").write_text(text, encoding="utf-8")
    commit(tmp_path, "Fix crash (#4)")
    commit(tmp_path, "Fix hang (#40)")
    prs = {n: changelog.PullRequest(n, f"PR {n}", {"bug"}, None) for n in (4, 40)}
    monkeypatch.setattr(changelog, "fetch_merged_prs", lambda _: prs)
    assert [e.prs for e in changelog.collect_entries([], text, "1.1.0")] == [[40]]


@pytest.mark.parametrize(
    ("content", "message"),
    [
        ("Added foo\n", "frontmatter"),
        ("---\ntype: nope\n---\nAdded foo\n", "unknown type"),
        ("---\nbreaking: Foo\n---\nAdded foo\n", "no `type`"),
        ("---\ntype: misc\npr: 3\n---\nAdded foo\n", "unknown frontmatter: pr"),
        ("---\ntype: misc\nbreaking:\n---\nAdded foo\n", "empty value: breaking"),
        (f"---\ntype: misc\nimage: {IMAGE}\n---\nAdded foo\n", "used together"),
        ("---\ntype: misc\nimage-alt: Foo\n---\nAdded foo\n", "used together"),
        (
            "---\ntype: misc\nimage: foo.png\nimage-alt: Foo\n---\nAdded foo\n",
            "uploaded to GitHub",
        ),
        ("---\ntype: misc\n---\n", "empty"),
        ("---\ntype: misc\n---\n* Added foo\n", "plain text"),
        ("---\ntype: misc\n---\nAdded foo:\n* one\n* two\n", "blank line"),
        ("---\ntype: misc\n---\nAdded foo:\n```\nfoo\n```\n", "blank line"),
    ],
)
def test_check_rejects_malformed_fragment(
    changelog, tmp_path, monkeypatch, capsys, content, message
):
    (tmp_path / "changelog.d" / "bad.md").write_text(content, encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["changelog.py", "check"])
    assert changelog.main() == 1
    assert message in capsys.readouterr().err


@pytest.mark.parametrize("args", [["1.2"], ["1.2.0", "--date", "tomorrow"]])
def test_build_rejects_invalid_arguments(changelog, monkeypatch, args):
    monkeypatch.setattr(sys, "argv", ["changelog.py", "build", *args])
    with pytest.raises(SystemExit):
        changelog.main()


@pytest.mark.parametrize(
    ("command", "message"),
    [
        ([sys.executable, "-c", "import sys; sys.exit('bad token')"], "bad token"),
        (["this-command-does-not-exist"], "not installed"),
    ],
)
def test_build_reports_command_failure(
    changelog, tmp_path, monkeypatch, capsys, command, message
):
    write_fragment(tmp_path, "foo.md", "feature", "Added `foo`")
    monkeypatch.setattr(changelog, "fetch_merged_prs", lambda _: changelog._run(*command))
    monkeypatch.setattr(sys, "argv", ["changelog.py", "build", "1.1.0"])
    assert changelog.main() == 1
    assert message in capsys.readouterr().err
    assert (tmp_path / "changelog.d" / "foo.md").exists()
    assert (tmp_path / "CHANGELOG.md").read_text(encoding="utf-8") == CHANGELOG


def test_fetch_merged_prs(changelog, monkeypatch):
    def gh_pr(number, login, is_bot, *labels):
        return {
            "number": number,
            "title": f"PR {number}",
            "labels": [{"name": label} for label in labels],
            "author": {"login": login, "is_bot": is_bot},
        }

    output = [
        gh_pr(1, "alice", False, "bug", "viewer"),
        gh_pr(2, "abey79", False),
        gh_pr(3, "app/dependabot", True),
    ]
    run = changelog._run
    monkeypatch.setattr(
        changelog,
        "_run",
        lambda *cmd: json.dumps(output) if cmd[0] == "gh" else run(*cmd),
    )
    assert changelog.fetch_merged_prs("1.0.0") == {
        1: changelog.PullRequest(1, "PR 1", {"bug", "viewer"}, "alice"),
        2: changelog.PullRequest(2, "PR 2", set(), None),
        3: changelog.PullRequest(3, "PR 3", set(), None),
    }


def test_build_dry_run(changelog, tmp_path, monkeypatch, capsys):
    write_fragment(tmp_path, "foo.md", "feature", "Added `foo`")
    monkeypatch.setattr(changelog, "fetch_merged_prs", lambda _: {})
    monkeypatch.setattr(sys, "argv", ["changelog.py", "build", "1.1.0", "--dry-run"])
    assert changelog.main() == 0
    captured = capsys.readouterr()
    assert "* Added `foo`\n" in captured.out
    assert "not part of any merged PR" in captured.err
    assert (tmp_path / "changelog.d" / "foo.md").exists()
    assert (tmp_path / "CHANGELOG.md").read_text(encoding="utf-8") == CHANGELOG


def test_build_rejects_malformed_fragment(changelog, tmp_path, monkeypatch, capsys):
    write_fragment(tmp_path, "bad.md", "nope", "Added `foo`")
    monkeypatch.setattr(sys, "argv", ["changelog.py", "build", "1.1.0"])
    assert changelog.main() == 1
    assert "changelog.d/bad.md: unknown type" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("names", "expected"),
    [
        (["@a"], "@a"),
        (["@a", "@b"], "@a and @b"),
        (["@a", "@b", "@c"], "@a, @b, and @c"),
    ],
)
def test_join_names(changelog, names, expected):
    assert changelog._join_names(names) == expected


def test_last_release_tag(changelog, tmp_path):
    git(tmp_path, "branch", "-M", "master")
    git(tmp_path, "switch", "-qc", "release/1.10.0")
    commit(tmp_path, "Release 1.10.0")
    git(tmp_path, "tag", "1.10.0rc1")
    git(tmp_path, "tag", "1.10.0")
    git(tmp_path, "tag", "1.9.0")
    git(tmp_path, "switch", "-q", "master")

    # `1.10.0` is found although it is not an ancestor of `master`
    assert changelog.last_release_tag("1.11.0") == "1.10.0"
    assert changelog.last_release_tag("1.10.0") == "1.9.0"
    assert changelog.last_release_tag("1.9.1") == "1.9.0"
    with pytest.raises(changelog.ChangelogError, match="no release tag before 1.0.0"):
        changelog.last_release_tag("1.0.0")


@pytest.mark.parametrize("patch_release", [False, True])
def test_fetch_merged_prs_before_tag(changelog, tmp_path, monkeypatch, patch_release):
    """PRs merged to `master` before the previous release was tagged on its branch."""

    def set_date(day):
        monkeypatch.setenv("GIT_AUTHOR_DATE", f"{day}T12:00:00Z")
        monkeypatch.setenv("GIT_COMMITTER_DATE", f"{day}T12:00:00Z")

    git(tmp_path, "branch", "-M", "master")
    git(tmp_path, "switch", "-qc", "release/1.1.0")
    set_date("2025-02-20")
    commit(tmp_path, "Release 1.1.0")
    git(tmp_path, "tag", "1.1.0")
    git(tmp_path, "switch", "-q", "master")
    set_date("2025-02-10")
    (tmp_path / "fix.txt").touch()
    commit(tmp_path, "Fix crash (#4)")
    if patch_release:
        monkeypatch.delenv("GIT_AUTHOR_DATE")
        monkeypatch.setenv("GIT_COMMITTER_DATE", "2025-02-25T12:00:00Z")
        git(tmp_path, "switch", "-qc", "release/1.1.1", "1.1.0")
        git(tmp_path, "cherry-pick", "master")

    commands = []
    run = changelog._run

    def fake_run(*command):
        if command[0] == "gh":
            commands.append(command)
            return "[]"
        return run(*command)

    monkeypatch.setattr(changelog, "_run", fake_run)
    changelog.fetch_merged_prs("1.1.0")
    assert "merged:>=2025-02-09" in commands[0]


def test_build_after_cherry_picks(changelog, tmp_path, monkeypatch, capsys):
    """Fixes merged to `master`, and cherry-picked to a release branch."""
    prs = {
        n: changelog.PullRequest(n, f"PR {n}", labels, "alice")
        for n, labels in {4: set(), 5: {"bug"}, 6: set(), 7: set(), 8: set()}.items()
    }
    monkeypatch.setattr(changelog, "fetch_merged_prs", lambda _: prs)

    def build(*args):
        monkeypatch.setattr(sys, "argv", ["changelog.py", "build", *args])
        assert changelog.main() == 0
        return capsys.readouterr()

    git(tmp_path, "branch", "-M", "master")
    git(tmp_path, "branch", "release/1.1.0")
    write_fragment(tmp_path, "crash.md", "bugfix", "Fixed a crash")
    commit(tmp_path, "Fix crash (#4)")
    (tmp_path / "bug.txt").touch()
    commit(tmp_path, "Fix bug (#5)")
    write_fragment(tmp_path, "foo.md", "feature", "Added `foo`")
    commit(tmp_path, "Add foo (#6)")

    git(tmp_path, "switch", "-q", "release/1.1.0")
    commit(tmp_path, "Bump version")
    git(tmp_path, "cherry-pick", "master~2", "master~1", "master")
    build("1.1.0", "--date", "2025-02-01")
    commit(tmp_path, "Release 1.1.0")
    git(tmp_path, "tag", "1.1.0")

    git(tmp_path, "switch", "-q", "master")
    write_fragment(tmp_path, "bar.md", "feature", "Added `bar`")
    commit(tmp_path, "Add bar (#7)")
    git(tmp_path, "merge", "--squash", "release/1.1.0")
    commit(tmp_path, "Release 1.1.0 (#9)")
    write_fragment(tmp_path, "foo.md", "feature", "Added `foo`, now faster")
    commit(tmp_path, "Improve foo (#8)")
    assert (tmp_path / "changelog.d" / "crash.md").exists()  # left behind by the merge

    result = build("1.2.0rc1")
    assert "crash.md is already released" in result.err
    assert "foo.md is partly released (#6)" in result.err
    text = (tmp_path / "CHANGELOG.md").read_text(encoding="utf-8")
    section = text[text.index("## 1.2.0") : text.index("## 1.1.0")]
    assert [line for line in section.splitlines() if line.startswith("* ")] == [
        f"* Added `foo`, now faster ({pr_link(6)}, {pr_link(8)}, "
        f"thanks to {user_link('alice')})",
        f"* Added `bar` ({pr_link(7)}, thanks to {user_link('alice')})",
    ]
    assert list((tmp_path / "changelog.d").iterdir()) == []


def test_notes(changelog, tmp_path, monkeypatch, capsys):
    def notes(version):
        monkeypatch.setattr(sys, "argv", ["changelog.py", "notes", version])
        code = changelog.main()
        captured = capsys.readouterr()
        return code, captured.out, captured.err

    assert notes("1.0.0") == (0, "### Bug fixes\n\n* Fixed something\n", "")

    code, out, _ = notes("1.1.0rc1")  # the date is only needed for the final release
    assert code == 0
    assert "Fixed an old bug" in out and "Fixed something" not in out
    code, _, err = notes("1.1.0")
    assert code == 1 and "release date of 1.1.0 is not set" in err

    code, _, err = notes("1.2.0")
    assert code == 1 and "no section for 1.2.0" in err

    write_fragment(tmp_path, "foo.md", "feature", "Added `foo`")
    code, _, err = notes("1.1.0rc1")
    assert code == 1 and "foo.md" in err


def test_notes_unlinks_references(changelog):
    """GitHub links `#123` and `@user` by itself, and needs them plain to list contributors."""
    others = (
        "see the [documentation](https://example.com), "
        "[#1](https://github.com/other/repo/pull/1), "
        "[#1](https://github.com/abey79/vpype/pull/12), "
        "and [@alice](https://example.com/alice)"
    )
    entry = changelog.Entry(
        type="misc", text=f"Changed, {others}", order=0, prs=[8, 12], authors=["a-b", "c"]
    )
    text, _ = changelog.merge_into_changelog(CHANGELOG, "1.2.0", [entry], None)
    assert changelog.release_notes(text, "1.2.0rc1") == (
        f"### Other changes\n\n* Changed, {others} (#8, #12, thanks to @a-b and @c)\n"
    )


@pytest.mark.parametrize("option", ["--overlay", "--points", "--colors"])
def test_changelog_image(tmp_path, option):
    output = tmp_path / "card.png"
    args = [output, "rect 0 0 3cm 2cm", "rect 0 0 3cm 2cm roundcorners 5mm", option]
    subprocess.run([sys.executable, SCRIPT.with_name("changelog_image.py"), *args], check=True)
    assert Image.open(output).size == (900, 240)
