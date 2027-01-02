"""Validate changelog fragments and assemble them into `CHANGELOG.md`.

Each user-facing change is described by a fragment in `changelog.d/` (see its README).
PRs with the `bug` label need no fragment: their title is used instead.
PRs with the `exclude from changelog` label are left out.

A fragment can also have an illustration, and describe how it affects existing scripts: this
is listed separately at the top of the release's section.

At release time, `build` adds links to the PRs and their contributors, merges the
entries into the release's section of `CHANGELOG.md`, and deletes the fragments.
It can run several times for the same version, e.g. once per release candidate: existing
entries are kept as they are, and new ones are added.

`notes` checks that the changelog is ready for a release, and prints its release notes.
There, the links added by `build` are plain `#123` and `@user`, which GitHub links by itself.

Usage:
    python scripts/changelog.py check
    python scripts/changelog.py build 1.16.0rc1 --dry-run
    python scripts/changelog.py build 1.16.0rc1
    python scripts/changelog.py build 1.16.0 --date 2027-01-15
    python scripts/changelog.py notes 1.16.0
"""

from __future__ import annotations

import argparse
import html
import json
import re
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Literal

ROOT = Path(__file__).resolve().parent.parent
FRAGMENT_DIR = ROOT / "changelog.d"
CHANGELOG = ROOT / "CHANGELOG.md"

EntryType = Literal["feature", "bugfix", "api", "misc"]

# CHANGELOG.md heading of each entry type, in the order the headings appear.
SECTIONS: dict[EntryType, str] = {
    "feature": "New features and improvements",
    "bugfix": "Bug fixes",
    "api": "API changes",
    "misc": "Other changes",
}
# Lists the `breaking` notes of the fragments, before the sections above.
BREAKING_SECTION = "Check your scripts"
BREAKING_INTRO = "Some of the changes below can affect existing scripts and pipelines:"

BUG_LABEL = "bug"
EXCLUDE_LABEL = "exclude from changelog"
DEPENDENCIES_LABEL = "dependencies"  # set by Dependabot

GITHUB_URL = "https://github.com"
PULL_URL = f"{GITHUB_URL}/abey79/vpype/pull"

# Authors who are not thanked in the changelog (bots never are).
NO_ACKNOWLEDGEMENT = {"abey79"}

# The width illustrations are displayed at, see `changelog.d/README.md`.
IMAGE_WIDTH = 300
IMAGE_URL_RE = re.compile(rf"{re.escape(GITHUB_URL)}/user-attachments/assets/[\w-]+")
PARAGRAPH_BREAK_RE = re.compile(r"\n(?:[ \t]*\n)+")
# list items, headings, and code fences
BLOCK_START_RE = re.compile(r"^\s*(?:(?:[*+-]|\d+[.)]|#+)\s|```|~~~)", re.MULTILINE)
PR_SUBJECT_RE = re.compile(r"\(#(\d+)\)$|^Merge pull request #(\d+) ")
# links made by `_pr_link` and `_user_link`
PR_LINK_RE = re.compile(rf"\[(#(\d+))\]\({re.escape(PULL_URL)}/\2\)")
USER_LINK_RE = re.compile(rf"\[(@([\w-]+))\]\({re.escape(GITHUB_URL)}/\2\)")


class ChangelogError(Exception):
    pass


@dataclass
class Fragment:
    path: Path
    type: EntryType
    text: str
    image: str | None = None
    image_alt: str | None = None
    breaking: str | None = None


@dataclass
class PullRequest:
    number: int
    title: str
    labels: set[str]
    author: str | None  # `None` for authors who are not acknowledged

    @property
    def excluded(self) -> bool:
        return EXCLUDE_LABEL in self.labels


@dataclass
class Entry:
    type: EntryType
    text: str
    order: int  # position of the first commit in the release range, for sorting
    prs: list[int] = field(default_factory=list)
    authors: list[str] = field(default_factory=list)
    image: str | None = None
    image_alt: str | None = None
    breaking: str | None = None

    def render(self) -> list[str]:
        """Render as a bullet, with any extra paragraphs indented below it."""
        first, *rest = PARAGRAPH_BREAK_RE.split(self.text, maxsplit=1)
        refs = [_pr_link(n) for n in self.prs]
        if self.authors:
            refs.append("thanks to " + _join_names([_user_link(a) for a in self.authors]))
        bullet = "* " + " ".join(first.split())
        if refs:
            bullet += f" ({', '.join(refs)})"
        if self.image:
            # on the same line, as a separate paragraph would space out the whole list
            alt = html.escape(self.image_alt or "")
            bullet += f'<br><img src="{self.image}" width="{IMAGE_WIDTH}" alt="{alt}">'
        lines = [bullet]
        if rest:
            lines.append("")
            lines += [f"  {line}" if line.strip() else "" for line in rest[0].splitlines()]
            lines.append("")
        return lines

    def render_breaking(self) -> list[str]:
        """Render the note on how the change affects existing scripts, if any."""
        if not self.breaking:
            return []
        refs = f" ({', '.join(_pr_link(n) for n in self.prs)})" if self.prs else ""
        return [f"* {self.breaking}{refs}"]


def _pr_link(number: int) -> str:
    return f"[#{number}]({PULL_URL}/{number})"


def _user_link(login: str) -> str:
    return f"[@{login}]({GITHUB_URL}/{login})"


def _unlink_references(text: str) -> str:
    """Turn PR and user links back into `#123` and `@user`, leaving other links alone.

    GitHub only lists the contributors of a release if they are mentioned without a link.
    """
    return USER_LINK_RE.sub(r"\1", PR_LINK_RE.sub(r"\1", text))


def _join_names(names: list[str]) -> str:
    if len(names) <= 2:
        return " and ".join(names)
    return ", ".join(names[:-1]) + ", and " + names[-1]


def release_version(version: str) -> str:
    """Return the final version, e.g. `1.16.0` for `1.16.0rc1`."""
    match = re.fullmatch(r"(\d+\.\d+\.\d+)(?:(?:a|b|rc)\d+)?", version)
    if match is None:
        raise argparse.ArgumentTypeError(f"invalid version: {version!r}")
    return match.group(1)


def full_version(version: str) -> str:
    """Validate a version and return it unchanged, e.g. `1.16.0rc1`."""
    release_version(version)
    return version


def fragment_paths() -> list[Path]:
    return sorted(p for p in FRAGMENT_DIR.glob("*.md") if p.name != "README.md")


def parse_fragment(path: Path) -> Fragment:
    """Parse a fragment, raising `ChangelogError` if it is malformed."""
    content = path.read_text(encoding="utf-8")
    match = re.fullmatch(r"---\n(.*?)\n---\n(.*)", content, re.DOTALL)
    if match is None:
        raise ChangelogError(
            f"changelog.d/{path.name}: must start with a `---` frontmatter block"
        )

    meta = {}
    for line in match.group(1).splitlines():
        key, sep, value = line.partition(":")
        if not sep:
            raise ChangelogError(
                f"changelog.d/{path.name}: invalid frontmatter line: {line!r}"
            )
        meta[key.strip()] = value.strip()

    if "type" not in meta:
        raise ChangelogError(f"changelog.d/{path.name}: the frontmatter has no `type`")
    if unknown := sorted(set(meta) - {"type", "image", "image-alt", "breaking"}):
        raise ChangelogError(
            f"changelog.d/{path.name}: unknown frontmatter: {', '.join(unknown)}"
        )
    if empty := [key for key, value in meta.items() if not value]:
        raise ChangelogError(f"changelog.d/{path.name}: empty value: {', '.join(empty)}")
    if ("image" in meta) != ("image-alt" in meta):
        raise ChangelogError(
            f"changelog.d/{path.name}: `image` and `image-alt` must be used together"
        )
    if "image" in meta and not IMAGE_URL_RE.fullmatch(meta["image"]):
        raise ChangelogError(
            f"changelog.d/{path.name}: `image` must be an image uploaded to GitHub "
            f"({GITHUB_URL}/user-attachments/assets/...)"
        )
    entry_type = next((t for t in SECTIONS if t == meta["type"]), None)
    if entry_type is None:
        raise ChangelogError(
            f"changelog.d/{path.name}: unknown type {meta['type']!r}, expected one of: "
            + ", ".join(SECTIONS)
        )

    text = match.group(2).strip()
    if not text:
        raise ChangelogError(f"changelog.d/{path.name}: the entry text is empty")
    if BLOCK_START_RE.match(text):
        raise ChangelogError(
            f"changelog.d/{path.name}: must start with plain text, "
            "not a list, heading, or code block"
        )
    if BLOCK_START_RE.search(PARAGRAPH_BREAK_RE.split(text, maxsplit=1)[0]):
        raise ChangelogError(
            f"changelog.d/{path.name}: add a blank line between "
            "the first paragraph and what follows"
        )
    return Fragment(
        path=path,
        type=entry_type,
        text=text,
        image=meta.get("image"),
        image_alt=meta.get("image-alt"),
        breaking=meta.get("breaking"),
    )


def _run(*command: str) -> str:
    """Run a command and return its output, raising `ChangelogError` if it fails."""
    try:
        return subprocess.run(
            command, cwd=ROOT, check=True, capture_output=True, encoding="utf-8"
        ).stdout
    except FileNotFoundError as exc:
        raise ChangelogError(f"`{command[0]}` is not installed") from exc
    except subprocess.CalledProcessError as exc:
        raise ChangelogError(
            f"`{' '.join(command[:3])}` failed: {exc.stderr.strip()}"
        ) from exc


def _git(*args: str) -> str:
    return _run("git", *args)


def last_release_tag(version: str) -> str:
    """Return the tag of the latest final release before `version`."""

    # Not `git describe`: releases are tagged on their release branch, which is squash-merged,
    # so their tags are not ancestors of `master`.
    def key(v: str) -> tuple[int, ...]:
        return tuple(int(part) for part in v.split("."))

    tags = [t for t in _git("tag").splitlines() if re.fullmatch(r"\d+\.\d+\.\d+", t)]
    earlier = [t for t in tags if key(t) < key(version)]
    if not earlier:
        raise ChangelogError(f"no release tag before {version} (run `git fetch --tags`?)")
    return max(earlier, key=key)


def pr_number(subject: str) -> int | None:
    match = PR_SUBJECT_RE.search(subject)
    return int(match.group(1) or match.group(2)) if match else None


def fetch_merged_prs(since_tag: str) -> dict[int, PullRequest]:
    """Fetch the PRs merged since `since_tag` with a single `gh` call."""
    # PRs may have been merged to `master` before the tag was created on its release branch.
    # Use the author dates, which cherry-picks preserve, with a margin for time zones.
    days = _git("log", "--format=%as", f"{since_tag}..HEAD").split()
    days = days or [_git("log", "-1", "--format=%as", since_tag).strip()]
    since = date.fromisoformat(min(days)) - timedelta(days=1)
    output = _run(
        "gh", "pr", "list", "--state", "merged", "--limit", "1000",
        "--search", f"merged:>={since}",
        "--json", "number,title,labels,author",
    )  # fmt: skip
    prs = {}
    for data in json.loads(output):
        login = data["author"]["login"]
        acknowledged = not data["author"]["is_bot"] and login not in NO_ACKNOWLEDGEMENT
        prs[data["number"]] = PullRequest(
            number=data["number"],
            title=data["title"],
            labels={label["name"] for label in data["labels"]},
            author=login if acknowledged else None,
        )
    return prs


def collect_entries(
    fragments: list[Fragment], changelog_text: str, version: str
) -> list[Entry]:
    tag = last_release_tag(version)
    commits = _git("log", "--reverse", "--format=%H %s", f"{tag}..HEAD").splitlines()
    order = {sha: i for i, (sha, _, _) in enumerate(c.partition(" ") for c in commits)}
    prs = fetch_merged_prs(tag)
    for _, _, subject in (c.partition(" ") for c in commits):
        n = pr_number(subject)
        if n is not None and n not in prs:
            print(
                f"warning: #{n} not found on GitHub, check if it needs an entry: {subject}",
                file=sys.stderr,
            )

    def released(n: int) -> bool:
        """Whether the PR is already in the changelog, e.g. from a release candidate."""
        return re.search(rf"#{n}\b", changelog_text) is not None

    def make_entry(type_: EntryType, text: str, pr_numbers: list[int], first: int) -> Entry:
        authors = []
        for n in pr_numbers:
            author = prs[n].author if n in prs else None
            if author and author not in authors:
                authors.append(author)
        return Entry(type=type_, text=text, order=first, prs=pr_numbers, authors=authors)

    entries = []
    prs_with_fragment: set[int] = set()
    for fragment in fragments:
        rel = fragment.path.relative_to(ROOT).as_posix()
        # ignore an earlier fragment of the same name, consumed by a release candidate
        deletion = _git(
            "log", "-1", "--diff-filter=D", "--format=%H", f"{tag}..HEAD", "--", rel
        ).strip()
        log = _git("log", "--reverse", "--format=%H %s", f"{deletion or tag}..HEAD", "--", rel)
        pr_numbers, first = [], len(order)
        for sha, _, subject in (line.partition(" ") for line in log.splitlines()):
            first = min(first, order.get(sha, first))
            n = pr_number(subject)
            if n is not None and n not in pr_numbers:
                pr_numbers.append(n)
        if not pr_numbers:
            print(f"warning: {rel} is not part of any merged PR", file=sys.stderr)
        prs_with_fragment.update(pr_numbers)
        # do not credit excluded PRs, e.g. for a typo fix, unless there is no other PR
        included = [n for n in pr_numbers if n not in prs or not prs[n].excluded]
        pr_numbers = included or pr_numbers
        # A PR cherry-picked to a release branch leaves its fragment behind on `master`
        done = [n for n in pr_numbers if released(n)]
        if done and done == pr_numbers:
            print(f"note: {rel} is already released, skipping it", file=sys.stderr)
            continue
        if done:
            refs = ", ".join(f"#{n}" for n in done)
            print(
                f"warning: {rel} is partly released ({refs}), edit its entry", file=sys.stderr
            )
        entry = make_entry(fragment.type, fragment.text, pr_numbers, first)
        entry.image, entry.image_alt = fragment.image, fragment.image_alt
        entry.breaking = fragment.breaking
        entries.append(entry)

    for i, (_, _, subject) in enumerate(c.partition(" ") for c in commits):
        n = pr_number(subject)
        if (
            n is not None
            and n in prs
            and BUG_LABEL in prs[n].labels
            and not prs[n].excluded
            and n not in prs_with_fragment
            and not released(n)
        ):
            entries.append(make_entry("bugfix", prs[n].title, [n], i))

    for n in dict.fromkeys(pr_number(c.partition(" ")[2]) for c in commits):
        if (
            n is not None
            and n in prs
            and not prs[n].labels & {BUG_LABEL, EXCLUDE_LABEL, DEPENDENCIES_LABEL}
            and n not in prs_with_fragment
            and not released(n)
        ):
            print(f"warning: #{n} has no fragment or label: {prs[n].title}", file=sys.stderr)

    return sorted(entries, key=lambda e: e.order)


def merge_into_changelog(
    changelog_text: str, version: str, entries: list[Entry], release_date: date | None
) -> tuple[str, str]:
    """Merge the entries into the section of `version`, creating it if needed.

    Returns the new changelog text and the rendered section.
    """
    lines = changelog_text.splitlines()
    start = next((i for i, line in enumerate(lines) if line.startswith("## ")), len(lines))
    if start < len(lines) and lines[start] == f"## {version}":
        end = next(
            (i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")),
            len(lines),
        )
        section = lines[start:end]
    else:
        end = start
        section = [f"## {version}", "", "Release date: UNRELEASED"]

    # split the section into its preamble and its `###` blocks
    preamble: list[str] = []
    blocks: list[tuple[str, list[str]]] = []
    for line in section:
        if line.startswith("### "):
            blocks.append((line[4:], []))
        elif blocks:
            blocks[-1][1].append(line)
        else:
            preamble.append(line)

    def strip(block: list[str]) -> list[str]:
        while block and not block[0].strip():
            block.pop(0)
        while block and not block[-1].strip():
            block.pop()
        return block

    blocks = [(heading, strip(body)) for heading, body in blocks]
    headings = [heading for heading, _ in blocks]
    canonical = list(SECTIONS.values())
    for type_, heading in SECTIONS.items():
        new = [line for e in entries if e.type == type_ for line in e.render()]
        if not new:
            continue
        if heading not in headings:
            later = [h for h in canonical[canonical.index(heading) + 1 :] if h in headings]
            pos = headings.index(later[0]) if later else len(blocks)
            blocks.insert(pos, (heading, []))
            headings.insert(pos, heading)
        blocks[headings.index(heading)][1].extend(strip(new))
    if breaking := [line for e in entries for line in e.render_breaking()]:
        if BREAKING_SECTION not in headings:
            blocks.insert(0, (BREAKING_SECTION, [BREAKING_INTRO, ""]))
            headings.insert(0, BREAKING_SECTION)
        blocks[headings.index(BREAKING_SECTION)][1].extend(breaking)
    blocks = [(heading, body) for heading, body in blocks if body]

    preamble = strip(preamble)
    if release_date is not None:
        preamble = [
            re.sub(r"^Release date: .*", f"Release date: {release_date}", line)
            for line in preamble
        ]
    rendered = [*preamble, ""]
    for heading, body in blocks:
        rendered += [f"### {heading}", "", *body, ""]
    rendered.append("")

    new_lines = lines[:start] + rendered + lines[end:]
    return "\n".join(new_lines).rstrip("\n") + "\n", "\n".join(rendered).rstrip("\n") + "\n"


def release_notes(changelog_text: str, version: str) -> str:
    """Return the entries of `version`, checking that they are ready to be released."""
    final = release_version(version)
    if leftover := [path.name for path in fragment_paths()]:
        raise ChangelogError(f"fragments not in CHANGELOG.md: {', '.join(leftover)}")
    match = re.search(
        rf"^## {re.escape(final)}\n+Release date: ([^\n]*)\n(.*?)(?=^## |\Z)",
        changelog_text,
        re.DOTALL | re.MULTILINE,
    )
    if match is None:
        raise ChangelogError(f"CHANGELOG.md has no section for {final}")
    if version == final:
        try:
            date.fromisoformat(match.group(1).strip())
        except ValueError:
            raise ChangelogError(f"the release date of {final} is not set") from None
    notes = match.group(2).strip()
    if not notes:
        raise ChangelogError(f"the section for {final} is empty")
    return _unlink_references(notes) + "\n"


def cmd_notes(args: argparse.Namespace) -> int:
    print(release_notes(CHANGELOG.read_text(encoding="utf-8"), args.version), end="")
    return 0


def cmd_check(_: argparse.Namespace) -> int:
    errors = []
    for path in fragment_paths():
        try:
            parse_fragment(path)
        except ChangelogError as exc:
            errors.append(str(exc))
    for error in errors:
        print(f"error: {error}", file=sys.stderr)
    return 1 if errors else 0


def cmd_build(args: argparse.Namespace) -> int:
    fragments = [parse_fragment(path) for path in fragment_paths()]
    changelog_text = CHANGELOG.read_text(encoding="utf-8")
    entries = collect_entries(fragments, changelog_text, args.version)
    new_text, section = merge_into_changelog(changelog_text, args.version, entries, args.date)

    if args.dry_run:
        print(section, end="")
        return 0

    CHANGELOG.write_text(new_text, encoding="utf-8")
    for fragment in fragments:
        fragment.path.unlink()
    print(
        f"Added {len(entries)} entries to CHANGELOG.md and deleted {len(fragments)} "
        "fragments. Review the result before committing."
    )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    sub = parser.add_subparsers(required=True)

    check = sub.add_parser("check", help="validate the fragments in changelog.d/")
    check.set_defaults(func=cmd_check)

    build = sub.add_parser("build", help="assemble the fragments into CHANGELOG.md")
    build.add_argument(
        "version",
        type=release_version,
        help="version being released, e.g. 1.16.0rc1 (added to the 1.16.0 section)",
    )
    build.add_argument(
        "--date", type=date.fromisoformat, help="release date to set (YYYY-MM-DD)"
    )
    build.add_argument(
        "--dry-run", action="store_true", help="print the release section, change nothing"
    )
    build.set_defaults(func=cmd_build)

    notes = sub.add_parser("notes", help="check and print the notes of a release")
    notes.add_argument("version", type=full_version, help="exact version, e.g. 1.16.0rc1")
    notes.set_defaults(func=cmd_notes)

    args = parser.parse_args()
    try:
        return args.func(args)
    except ChangelogError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
