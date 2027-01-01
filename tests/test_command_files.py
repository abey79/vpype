from __future__ import annotations

import io
import sys

import pytest

from vpype_cli import DebugData, cli, execute

# noinspection PyProtectedMember
from vpype_cli.cli import extract_arguments

from .utils import TESTS_DIRECTORY


@pytest.mark.parametrize(
    ("input_text", "expected"),
    [
        ("a b", ["a", "b"]),
        ("a\nb", ["a", "b"]),
        ("\n\n\n\n\na\nb\n\n \n", ["a", "b"]),
        ("   a   \n  b  ", ["a", "b"]),
        ("# comment \na b", ["a", "b"]),
        ("   # comment \na b", ["a", "b"]),
        ("\n\n   # comment \na b", ["a", "b"]),
        ("a 'b c de '", ["a", "b c de "]),
        ('a "b c de "', ["a", "b c de "]),
        ("a  # comment  \n b", ["a", "b"]),
    ],
)
def test_extract_arguments(input_text, expected):
    assert extract_arguments(io.StringIO(input_text)) == expected


def test_include(runner):
    result = runner.invoke(cli, f"-I '{TESTS_DIRECTORY / 'data/include.vpy'}' dbsample dbdump")
    data = DebugData.load(result.output)[0]

    # expecting 4x 100 random lines
    assert result.exit_code == 0
    assert data.count == 400


def test_include_non_ascii(tmp_path):
    path = tmp_path / "include.vpy"
    path.write_text("line 0 0 10 10 name 'Größe 線'", encoding="utf-8")

    doc = execute(f"-I '{path}'")
    assert doc.layers[1].property("vp_name") == "Größe 線"


def test_history_non_ascii(runner, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["vpype", "-H", "name", "線"])

    assert runner.invoke(cli, "-H line 0 0 10 10").exit_code == 0
    history = (tmp_path / "vpype_history.txt").read_text(encoding="utf-8")
    assert history == "vpype -H name '線'\n"
