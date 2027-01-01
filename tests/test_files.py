"""Run a bunch of tests on the svg collection."""

from __future__ import annotations

import difflib
import io
import os
import re
import subprocess
import sys

import click
import numpy as np
import pytest

import vpype as vp
import vpype_cli
from vpype_cli import DebugData, cli

from .utils import TEST_FILE_DIRECTORY


def _write_svg_file(tmp_path, svg) -> str:
    path = str(tmp_path / "file.svg")
    with open(path, "w") as fp:
        fp.write(svg)

    return path


TEST_FILES = [
    os.path.join(directory, file)
    for directory, _, filenames in os.walk(TEST_FILE_DIRECTORY)
    for file in filenames
    if file.endswith(".svg") and not file.startswith("_")
]


@pytest.mark.parametrize("path", TEST_FILES)
def test_read_must_succeed(runner, path):
    result = runner.invoke(cli, ["read", path])
    assert result.exit_code == 0


@pytest.mark.parametrize("path", TEST_FILES)
def test_read_single_layer_must_succeed(runner, path):
    result = runner.invoke(cli, ["read", "-m", path])
    assert result.exit_code == 0


@pytest.mark.parametrize("path", TEST_FILES)
def test_read_svg_should_not_generate_duplicate_points(path):
    line_collection, _, _ = vp.read_svg(path, quantization=1)
    for line in line_collection:
        assert np.all(line[1:] != line[:-1])


METADATA_PATTERN = re.compile(r"<metadata>.*</metadata>", flags=re.DOTALL)


@pytest.mark.skip(reason="Write is currently not idempotent for some reason")
@pytest.mark.parametrize("path", TEST_FILES)
def test_write_is_idempotent(runner, path, tmp_path):  # pragma: no cover
    output1 = tmp_path / "output1.svg"
    output2 = tmp_path / "output2.svg"
    runner.invoke(cli, ["read", path, "write", str(output1)])
    runner.invoke(cli, ["read", str(output1), "write", str(output2)])

    txt1 = METADATA_PATTERN.sub("", output1.read_text())
    txt2 = METADATA_PATTERN.sub("", output2.read_text())

    # avoid using pytest's assert equality, which is very slow
    if txt1 != txt2:
        for line in difflib.unified_diff(txt1.split("\n"), txt2.split("\n"), lineterm=""):
            print(line)
        assert False


@pytest.mark.parametrize(
    ("svg_content", "line_count"),
    [
        ('<circle cx="500" cy="500" r="40"/>', 1),
        ('<circle cx="500" cy="500" r="40" style="visibility:collapse"/>', 0),
        ('<circle cx="500" cy="500" r="40" style="visibility:hidden"/>', 0),
        ('<circle cx="500" cy="500" r="40" style="display:none"/>', 0),
        ('<g style="visibility: hidden"><circle cx="500" cy="500" r="40"/></g>', 0),
        ('<g style="visibility: collapse"><circle cx="500" cy="500" r="40"/></g>', 0),
        (
            """<g style="visibility: collapse">
            <circle cx="500" cy="500" r="40" style="visibility:visible" />
            </g>""",
            1,
        ),
        (
            """<g style="visibility: hidden">
            <circle cx="500" cy="500" r="40" style="visibility:visible" />
            </g>""",
            1,
        ),
        (
            """<g style="display: none">
            <circle cx="500" cy="500" r="40" style="visibility:visible" />
            </g>""",
            0,
        ),
        ('<circle cx="500" cy="500" r="40" stroke="red" stroke-opacity="0" fill="none"/>', 0),
        ('<circle cx="500" cy="500" r="40" style="stroke:#f000;fill:rgba(0,0,0,0)"/>', 0),
        ('<circle cx="500" cy="500" r="40" stroke="rgb(1 2 3 / 0)" fill="none"/>', 0),
        ('<circle cx="500" cy="500" r="40" stroke="none" fill="rgb(1 2 3 / 0%)"/>', 0),
        ('<circle cx="500" cy="500" r="40" fill="transparent"/>', 0),
        ('<circle cx="500" cy="500" r="40" opacity="0"/>', 0),
        ('<g style="opacity:0"><circle cx="500" cy="500" r="40" stroke="red"/></g>', 0),
        ('<line x2="40" stroke="red" stroke-opacity="0"/>', 0),
        ('<circle cx="500" cy="500" r="40" stroke="red" stroke-opacity="0" fill="blue"/>', 1),
        ('<circle cx="500" cy="500" r="40" stroke="red" fill="blue" fill-opacity="0"/>', 1),
        ('<circle cx="500" cy="500" r="40" stroke="red" stroke-opacity="0"/>', 1),
        (
            '<circle cx="500" cy="500" r="40" stroke="#ff000001" fill="none"/>',
            1,
        ),
        ('<circle cx="500" cy="500" r="40" opacity="0.5"/>', 1),
        ('<circle cx="500" cy="500" r="40" opacity="invalid"/>', 1),
        ('<circle cx="500" cy="500" r="40" stroke="none" fill="none"/>', 1),
        ('<text x="500" y="500">Hello</text><circle cx="500" cy="500" r="40"/>', 1),
        ('<circle cx="500" cy="500" r="40" fill="none"/>', 1),
    ],
)
def test_read_svg_visibility(svg_content, line_count, tmp_path):
    svg = f"""<?xml version="1.0"?>
<svg xmlns:xlink="http://www.w3.org/1999/xlink" xmlns="http://www.w3.org/2000/svg"
    width="1000" height="1000">
        {svg_content}
</svg>
"""
    path = _write_svg_file(tmp_path, svg)
    lc, _, _ = vp.read_svg(path, 1.0)
    assert len(lc) == line_count
    assert sum(map(len, vp.read_multilayer_svg(path, 1.0).layers.values())) == line_count
    doc = vp.read_svg_by_attributes(path, ["stroke"], 1.0)
    assert sum(map(len, doc.layers.values())) == line_count


DEFAULT_WIDTH = 666
DEFAULT_HEIGHT = 999


@pytest.mark.parametrize(
    ["params", "expected"],
    [
        ('width="1200" height="2000"', (1200, 2000)),
        ("", (DEFAULT_WIDTH, DEFAULT_HEIGHT)),
        ('width="1200" height="2000" viewBox="0 0 100 200"', (1200, 2000)),
    ],
)
def test_read_svg_width_height(params, expected, tmp_path):
    path = _write_svg_file(
        tmp_path,
        f"""<?xml version="1.0"?>
<svg xmlns:xlink="http://www.w3.org/1999/xlink" xmlns="http://www.w3.org/2000/svg"
   {params}>
</svg>
""",
    )

    lc, width, height = vp.read_svg(
        path, quantization=0.1, default_width=DEFAULT_WIDTH, default_height=DEFAULT_HEIGHT
    )
    assert width == expected[0]
    assert height == expected[1]


def test_read_with_viewbox(tmp_path):
    path = _write_svg_file(
        tmp_path,
        """<?xml version="1.0"?>
    <svg xmlns:xlink="http://www.w3.org/1999/xlink" xmlns="http://www.w3.org/2000/svg"
       width="100" height="100" viewBox="50 50 10 10">
       <line x1="50" y1="50" x2="60" y2="60" />
    </svg>
    """,
    )

    lc, width, height = vp.read_svg(path, quantization=0.1)
    assert width == 100
    assert height == 100
    assert len(lc) == 1
    assert np.all(np.isclose(lc[0], np.array([0, 100 + 100j])))


@pytest.mark.parametrize("mode", ["", "--single-layer", "--attr stroke"])
def test_read_ppi(tmp_path, mode):
    path = _write_svg_file(
        tmp_path,
        '<svg width="72px" height="1in">'
        '<line x1="6.35mm" y1="18" x2="108" y2="18" stroke="red" stroke-width="1.5"/>'
        "</svg>",
    )

    # At 72 ppi this page is a square. Crop at its right edge, not at the 72 px mark.
    doc = vpype_cli.execute(f"read {mode} --ppi 72 '{path}'")
    assert doc.page_size == pytest.approx((96, 96))
    assert doc[1][0] == pytest.approx([24 + 24j, 96 + 24j])
    assert doc[1].property(vp.METADATA_FIELD_PEN_WIDTH) == pytest.approx(2)


def test_read_ppi_viewbox_only():
    """Illustrator may leave out the width and height."""
    svg = io.StringIO('<svg viewBox="0 0 72 144"><path d="M0 0L36 72"/></svg>')
    lines, width, height = vp.read_svg(svg, quantization=0.1, ppi=72)
    assert (width, height) == pytest.approx((96, 192))
    assert lines[0] == pytest.approx([0, 48 + 96j])


def test_read_ppi_css_translation():
    svg = io.StringIO(
        '<svg width="72px" height="72px">'
        '<path d="M0 18H36" style="transform:translate(0.125in, 0px)"/>'
        "</svg>"
    )
    lines, _, _ = vp.read_svg(svg, quantization=0.1, ppi=72)
    assert lines[0] == pytest.approx([12 + 24j, 60 + 24j])


def test_read_ppi_display_size(tmp_path):
    path = _write_svg_file(
        tmp_path,
        '<svg viewBox="0 0 72 144"><path d="M0 0L72 144"/></svg>',
    )

    doc = vpype_cli.execute(f"read --ppi 72 --display-size 1inx2in '{path}'")
    assert doc.page_size == pytest.approx((96, 192))
    assert doc[1][0] == pytest.approx([0, 96 + 192j])


def test_read_ppi_preserve_aspect_ratio():
    svg = io.StringIO(
        '<svg width="7.2e1px" height="72px" viewBox="0 0 72 36" '
        'preserveAspectRatio="xMaxYMax meet"><path d="M0 0L72 36"/></svg>'
    )
    lines, width, height = vp.read_svg(svg, quantization=0.1, ppi=72)
    assert (width, height) == pytest.approx((96, 96))
    assert lines[0] == pytest.approx([48j, 96 + 96j])


@pytest.mark.parametrize("ppi", ["0", "-1", "inf", "nan"])
def test_read_invalid_ppi(runner, ppi):
    result = runner.invoke(cli, ["read", "--ppi", ppi, "-"], input="<svg/>")
    assert result.exit_code == 2
    assert "positive finite" in result.output


def test_read_stdin(runner):
    svg = """<?xml version="1.0"?>
    <svg xmlns:xlink="http://www.w3.org/1999/xlink" xmlns="http://www.w3.org/2000/svg"
        width="1000" height="1000">
      <circle cx="500" cy="500" r="40"/>
    </svg>
    """

    result = runner.invoke(cli, "read - dbsample dbdump", input=svg)
    data = DebugData.load(result.output)

    assert result.exit_code == 0
    assert data[0].count == 1


@pytest.mark.parametrize(
    ["svg", "expected_metadata"],
    [
        pytest.param(
            """<?xml version="1.0"?><svg>
                <line x1="0" y1="0" x2="10" y2="10" fill="red" />
            </svg>""",
            {1: {"svg_fill": "red"}},
            id="lone_line",
        ),
        pytest.param(
            """<?xml version="1.0"?><svg font="#f00">
                <line x1="0" y1="0" x2="10" y2="10" fill="red" />
            </svg>""",
            {0: {"svg_font": "#f00"}, 1: {"svg_fill": "red"}},
            id="lone_line_svg_attrib",
        ),
        pytest.param(
            """<?xml version="1.0"?><svg fill="blue">
                <line x1="0" y1="0" x2="10" y2="10" fill="red" />
            </svg>""",
            {1: {"svg_fill": "red"}},
            id="lone_line_svg_attrib_conflict",
        ),
        pytest.param(
            """<?xml version="1.0"?><svg fill="blue">
                <line x1="0" y1="0" x2="10" y2="10" fill="red" />
                <line x1="0" y1="0" x2="10" y2="10" fill="green" />
            </svg>""",
            {1: {"svg_fill": None}},
            id="two_line_inconsistent",
        ),
        pytest.param(
            """<?xml version="1.0"?><svg fill="blue">
                <line x1="0" y1="0" x2="10" y2="10" fill="red" />
                <g id="1">
                    <line x1="0" y1="0" x2="10" y2="10" fill="red" />
                </g>
            </svg>""",
            {1: {"svg_fill": "red"}},
            id="group_1_with_lone_line_svg_attrib_conflict",
        ),
        pytest.param(
            """<?xml version="1.0"?><svg fill="blue">
                <g id="1">
                    <line x1="0" y1="0" x2="10" y2="10" fill="red" />
                </g>
            </svg>""",
            {1: {"svg_fill": "red"}},
            id="group_1_svg_attrib_conflict",
        ),
        pytest.param(
            """<?xml version="1.0"?><svg fill="blue">
                <g id="1">
                    <line x1="0" y1="0" x2="10" y2="10" fill="red" />
                    <line x1="0" y1="0" x2="10" y2="10" fill="green" />
                </g>
            </svg>""",
            {1: {"svg_fill": None}},
            id="inconsistent_group1",
        ),
        pytest.param(
            """<?xml version="1.0"?><svg fill="blue">
                <g id="1">
                    <line x1="0" y1="0" x2="10" y2="10" fill="red" />
                    <line x1="0" y1="0" x2="10" y2="10" fill="red" />
                </g>
                <g fill="blue">
                    <circle cx="0" cy="0" r="10" />
                    <circle cx="0" cy="0" r="10" />
                </g>
                <g fill="green">
                    <circle cx="0" cy="0" r="10" fill="#666"/>
                    <circle cx="0" cy="0" r="10" fill="#666" />
                </g>
            </svg>""",
            {0: {"svg_fill": "blue"}, 1: {"svg_fill": "red"}, 2: {}, 3: {"svg_fill": "#666"}},
            id="multi_layer",
        ),
    ],
)
def test_read_multilayer_metadata(tmp_path, svg, expected_metadata):
    path = _write_svg_file(tmp_path, svg)
    doc = vp.read_multilayer_svg(path, quantization=0.1, crop=False)

    for k, v in expected_metadata.get(0, {}).items():
        if v is None:
            assert k not in doc.metadata
        else:
            assert k in doc.metadata
            assert doc.metadata[k] == v

    for lid in doc.layers:
        layer = doc.layers[lid]

        assert lid in expected_metadata
        for k, v in expected_metadata[lid].items():
            if v is None:
                assert k not in layer.metadata
            else:
                assert k in layer.metadata
                assert layer.metadata[k] == v


@pytest.mark.parametrize(
    ["svg", "expected_metadata"],
    [
        pytest.param(
            """<?xml version="1.0"?><svg>
                <line x1="0" y1="0" x2="10" y2="10" fill="red" />
            </svg>""",
            {"svg_fill": "red"},
            id="lone_line",
        ),
        pytest.param(
            """<?xml version="1.0"?><svg stroke="#f00">
                <line x1="0" y1="0" x2="10" y2="10" fill="red" />
            </svg>""",
            {"svg_fill": "red", "svg_stroke": "#f00"},
            id="lone_line_svg_attrib",
        ),
        pytest.param(
            """<?xml version="1.0"?><svg fill="blue">
                <line x1="0" y1="0" x2="10" y2="10" fill="red" />
            </svg>""",
            {"svg_fill": "red"},
            id="lone_line_svg_attrib_conflict",
        ),
        pytest.param(
            """<?xml version="1.0"?><svg fill="blue">
                <line x1="0" y1="0" x2="10" y2="10" fill="red" />
                <line x1="0" y1="0" x2="10" y2="10" fill="green" />
            </svg>""",
            {"svg_fill": None},
            id="two_line_inconsistent",
        ),
        pytest.param(
            """<?xml version="1.0"?><svg fill="blue">
                <line x1="0" y1="0" x2="10" y2="10" fill="red" />
                <g id="1">
                    <line x1="0" y1="0" x2="10" y2="10" fill="red" />
                </g>
            </svg>""",
            {"svg_fill": "red"},
            id="group_1_with_lone_line_svg_attrib_conflict",
        ),
        pytest.param(
            """<?xml version="1.0"?><svg fill="blue">
                <g id="1">
                    <line x1="0" y1="0" x2="10" y2="10" fill="red" />
                </g>
            </svg>""",
            {"svg_fill": "red"},
            id="group_1_svg_attrib_conflict",
        ),
        pytest.param(
            """<?xml version="1.0"?><svg fill="blue">
                <g id="1">
                    <line x1="0" y1="0" x2="10" y2="10" fill="red" />
                    <line x1="0" y1="0" x2="10" y2="10" fill="green" />
                </g>
            </svg>""",
            {"svg_fill": None},
            id="inconsistent_group1",
        ),
    ],
)
def test_read_metadata(tmp_path, svg, expected_metadata):
    path = _write_svg_file(tmp_path, svg)
    lc, _, _ = vp.read_svg(path, quantization=0.1, crop=False)

    assert lc.metadata

    for k, v in expected_metadata.items():
        if v is None:
            assert k not in lc.metadata
        else:
            assert k in lc.metadata
            assert lc.metadata[k] == v


@pytest.mark.parametrize(
    ["attribs", "expected"],
    [
        (
            'style="stroke:rgb(93.333% 92.941% 91.373% / 0.39216);"',
            vp.Color(238, 237, 233, 100),
        ),
        ('stroke="rgb(255 0 0 / 0.2)" stroke-opacity="0.5"', vp.Color(255, 0, 0, 128)),
    ],
)
def test_read_css_color4_stroke(tmp_path, attribs, expected):
    svg = f'<?xml version="1.0"?><svg><line x1="0" y1="0" x2="10" y2="10" {attribs} /></svg>'
    lc, _, _ = vp.read_svg(_write_svg_file(tmp_path, svg), quantization=0.1, crop=False)

    assert lc.metadata[vp.METADATA_FIELD_COLOR] == expected


def test_read_layer_name(runner):
    res = runner.invoke(
        cli,
        ["read", str(TEST_FILE_DIRECTORY / "misc" / "multilayer_named_layers.svg")]
        + f"propget -l all {vp.METADATA_FIELD_NAME}".split(),
    )

    assert res.exit_code == 0
    assert (
        res.stdout
        == """layer 1 property vp_name: (str) my layer 1
layer 2 property vp_name: (str) my layer 2
layer 3 property vp_name: (str) my layer 3
"""
    )


def test_read_by_attribute():
    def _prop_set(document: vp.Document, prop: str) -> set:
        return {layer.property(prop) for layer in document.layers.values()}

    file = TEST_FILE_DIRECTORY / "misc" / "multilayer_by_attributes.svg"
    doc = vp.read_svg_by_attributes(str(file), ["stroke"], 0.1)
    assert len(doc.layers) == 2
    assert _prop_set(doc, "vp_color") == {vp.Color("#906"), vp.Color("#00f")}

    doc = vp.read_svg_by_attributes(str(file), ["stroke", "stroke-width"], 0.1)
    assert len(doc.layers) == 3
    assert _prop_set(doc, "vp_color") == {vp.Color("#906"), vp.Color("#00f")}
    assert sorted(_prop_set(doc, "vp_pen_width")) == pytest.approx([1, 4])


def test_read_pen_width_only_when_specified(tmp_path):
    # #407: vp_pen_width must not be set when the SVG does not specify a stroke-width
    path = _write_svg_file(
        tmp_path,
        '<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100">'
        '<path d="M10,10 L50,50" stroke="red"/></svg>',
    )
    lc, _, _ = vp.read_svg(path, quantization=0.1)
    assert vp.METADATA_FIELD_PEN_WIDTH not in lc.metadata

    path = _write_svg_file(
        tmp_path,
        '<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100">'
        '<path d="M10,10 L50,50" stroke="red" stroke-width="2.5"/></svg>',
    )
    lc, _, _ = vp.read_svg(path, quantization=0.1)
    assert lc.metadata[vp.METADATA_FIELD_PEN_WIDTH] == pytest.approx(2.5)


@pytest.mark.parametrize(
    ("attribs", "expected"),
    [
        ("", None),
        ('fill="red"', None),
        ('stroke="none"', None),
        ('style="stroke:none"', None),
        ('stroke="black"', vp.Color("black")),
        ('style="stroke:red"', vp.Color("red")),
    ],
)
def test_read_color_only_when_specified(tmp_path, attribs, expected):
    path = _write_svg_file(
        tmp_path,
        '<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100">'
        f'<path d="M10,10 L50,50" {attribs}/></svg>',
    )
    lc, _, _ = vp.read_svg(path, quantization=0.1)
    assert lc.metadata.get(vp.METADATA_FIELD_COLOR) == expected


@pytest.mark.parametrize(
    "dot",
    [
        '<path d="M26.5,28.5H26.5V28.5"/>',
        '<polyline points="26.5,28.5 26.5,28.5"/>',
        '<polygon points="26.5,28.5 26.5,28.5 26.5,28.5"/>',
        '<path d="M26.5,28.5 Q26.5,28.5 26.5,28.5"/>',
    ],
)
def test_read_keep_points(tmp_path, dot):
    path = _write_svg_file(
        tmp_path,
        '<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100">'
        f'<g fill="none" stroke="black" stroke-width="1">{dot}</g>'
        '<path d="M10,10 M20,20" fill="none" stroke="black" stroke-width="1"/>'
        "</svg>",
    )

    lc_default, _, _ = vp.read_svg(path, quantization=0.1, crop=False)
    assert len(lc_default) == 0

    lc_keep, _, _ = vp.read_svg(path, quantization=0.1, crop=False, keep_points=True)
    assert len(lc_keep) == 1
    assert np.array_equal(lc_keep[0], [26.5 + 28.5j, 26.5 + 28.5j])

    doc_default = vp.read_multilayer_svg(path, quantization=0.1, crop=False)
    assert doc_default.is_empty()

    doc_keep = vp.read_multilayer_svg(path, quantization=0.1, crop=False, keep_points=True)
    assert len(doc_keep.layers[1]) == 1
    assert np.array_equal(doc_keep.layers[1][0], [26.5 + 28.5j, 26.5 + 28.5j])

    doc_attr_default = vp.read_svg_by_attributes(
        path, attributes=["stroke"], quantization=0.1, crop=False
    )
    assert doc_attr_default.is_empty()

    doc_attr_keep = vp.read_svg_by_attributes(
        path, attributes=["stroke"], quantization=0.1, crop=False, keep_points=True
    )
    assert len(doc_attr_keep.layers[1]) == 1
    assert np.array_equal(doc_attr_keep.layers[1][0], [26.5 + 28.5j, 26.5 + 28.5j])

    cli_default = vpype_cli.execute(f"read --no-crop '{path}'")
    assert cli_default.is_empty()

    cli_keep = vpype_cli.execute(f"read --keep-points --no-crop '{path}'")
    assert len(cli_keep.layers[1]) == 1
    assert np.array_equal(cli_keep.layers[1][0], [26.5 + 28.5j, 26.5 + 28.5j])

    cli_single = vpype_cli.execute(f"read --single-layer --keep-points --no-crop '{path}'")
    assert len(cli_single.layers[1]) == 1
    assert np.array_equal(cli_single.layers[1][0], [26.5 + 28.5j, 26.5 + 28.5j])

    cli_attr = vpype_cli.execute(f"read --attr stroke --keep-points --no-crop '{path}'")
    assert len(cli_attr.layers[1]) == 1
    assert np.array_equal(cli_attr.layers[1][0], [26.5 + 28.5j, 26.5 + 28.5j])


@pytest.mark.parametrize("keep_points", [False, True])
@pytest.mark.parametrize("simplify", [False, True])
@pytest.mark.parametrize(
    "path_data",
    ["M10,10 C10.15,10 10,10.15 10,10", "M10,10 C10.2,10 10.2,10 10,10"],
)
def test_read_small_closed_curve(tmp_path, path_data, simplify, keep_points):
    """Closed curves smaller than the quantization are not zero-length paths."""
    path = _write_svg_file(
        tmp_path,
        '<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100">'
        f'<path d="{path_data}"/></svg>',
    )
    lc, _, _ = vp.read_svg(
        path, quantization=0.4, simplify=simplify, crop=False, keep_points=keep_points
    )
    assert len(lc) == 1
    assert np.array_equal(lc[0], [10 + 10j, 10 + 10j])


def test_read_layer_assumes_single_layer(caplog):
    test_file = TEST_FILE_DIRECTORY / "misc" / "multilayer.svg"
    doc = vpype_cli.execute(f"read --layer 2 '{test_file}'", global_opt="-vv")

    assert "assuming single-layer mode" in caplog.text
    assert len(doc.layers) == 1
    assert 2 in doc.layers


def test_read_single_layer_attr_warning(caplog):
    test_file = TEST_FILE_DIRECTORY / "misc" / "multilayer_by_attributes.svg"
    doc = vpype_cli.execute(f"read -m -a stroke '{test_file}'")

    assert "`--attr` is ignored in single-layer mode" in caplog.text
    assert len(doc.layers) == 1
    assert 1 in doc.layers


def test_write_svg_svg_props(capsys):
    vpype_cli.execute(
        "line 0 0 10 10 layout a5 propset -l1 svg_stroke-dasharray '1 2' write -r -f svg -"
    )
    assert 'stroke-dasharray="1 2"' in capsys.readouterr().out


def test_write_svg_svg_props_namespace(capsys):
    vpype_cli.execute(
        "line 0 0 10 10 layout a5 propset -g svg_inkscape_version '1.1.0' write -r -f svg -"
    )
    assert 'inkscape:version="1.1.0"' in capsys.readouterr().out


def test_write_svg_svg_props_unknown_namespace(capsys):
    vpype_cli.execute(
        "line 0 0 10 10 layout a5 propset -g svg_unknown_version '1.1.0' write -r -f svg -"
    )
    assert 'unknown:version="1.1.0"' not in capsys.readouterr().out


def test_write_opacity_100pct(capsys):
    vpype_cli.execute("line 0 0 10 10 color red write -f svg -")
    assert 'stroke="#ff0000"' in capsys.readouterr().out


def test_write_opacity_50pct(capsys):
    vpype_cli.execute("line 0 0 10 10 color '#ff00007f' write -f svg -")
    output = capsys.readouterr().out
    assert 'stroke="#ff0000"' in output
    assert 'stroke-opacity="0.498"' in output


def test_read_no_fail():
    with pytest.raises(click.BadParameter):
        vpype_cli.execute("read doesnotexist.svg")
    vpype_cli.execute("read --no-fail doesnotexist.svg")


def test_read_sets_source_properties():
    test_file = TEST_FILE_DIRECTORY / "misc" / "multilayer.svg"
    doc = vpype_cli.execute(f"read '{test_file}'")
    assert doc.property(vp.METADATA_FIELD_SOURCE) == test_file
    assert doc.property(vp.METADATA_FIELD_SOURCE_LIST) == {test_file}


def test_read_by_attrs_sets_source_properties():
    test_file = TEST_FILE_DIRECTORY / "misc" / "multilayer.svg"
    doc = vpype_cli.execute(f"read -a fill -a stroke '{test_file}'")
    assert doc.property(vp.METADATA_FIELD_SOURCE) == test_file
    assert doc.property(vp.METADATA_FIELD_SOURCE_LIST) == {test_file}


def test_read_single_layer_sets_source_properties():
    test_file = TEST_FILE_DIRECTORY / "misc" / "multilayer.svg"
    doc = vpype_cli.execute(f"read --layer 1 '{test_file}'")
    assert doc.property(vp.METADATA_FIELD_SOURCE_LIST) == {test_file}
    assert len(doc.layers) == 1
    assert doc.layers[1].property(vp.METADATA_FIELD_SOURCE) == test_file


def test_read_stdin_sets_source_properties(monkeypatch):
    test_file = TEST_FILE_DIRECTORY / "misc" / "multilayer.svg"
    monkeypatch.setattr("sys.stdin", io.TextIOWrapper(io.BytesIO(test_file.read_bytes())))

    doc = vpype_cli.execute("read -")
    assert vp.METADATA_FIELD_SOURCE not in doc.metadata
    assert doc.sources == set()


def test_read_single_layer_stdin_sets_source_properties(monkeypatch):
    test_file = TEST_FILE_DIRECTORY / "misc" / "multilayer.svg"
    monkeypatch.setattr("sys.stdin", io.TextIOWrapper(io.BytesIO(test_file.read_bytes())))

    doc = vpype_cli.execute("read -l1 -")
    assert vp.METADATA_FIELD_SOURCE not in doc.metadata
    assert vp.METADATA_FIELD_SOURCE not in doc.layers[1].metadata
    assert doc.sources == set()


def test_read_by_attr_stdin_sets_source_properties(monkeypatch):
    test_file = TEST_FILE_DIRECTORY / "misc" / "multilayer.svg"
    monkeypatch.setattr("sys.stdin", io.TextIOWrapper(io.BytesIO(test_file.read_bytes())))

    doc = vpype_cli.execute("read -a stroke -a fill -")
    assert vp.METADATA_FIELD_SOURCE not in doc.metadata
    assert doc.sources == set()


def test_write_layer_label_help_example(runner, capsys):
    """The `--layer-label` example of `write --help` must work as is."""
    help_text = runner.invoke(cli, "write --help").output
    label = re.search(r'--layer-label "(.*)"', help_text)[1]

    vpype_cli.execute(f'line -l 3 0 0 10 10 write --layer-label "{label}" -f svg -')
    assert 'inkscape:label="Pen 3"' in capsys.readouterr().out


@pytest.mark.parametrize("name", ["output", "output.dxf"])
def test_write_unknown_format_error(runner, tmp_path, name):
    first, second = tmp_path / name, tmp_path / "output.svg"
    res = runner.invoke(
        cli, ["line", "0", "0", "1cm", "1cm", "write", str(first), "write", str(second)]
    )

    assert res.exit_code == 2
    assert "format could not be inferred or format unknown" in " ".join(res.stderr.split())
    assert list(tmp_path.iterdir()) == []  # the pipeline stops there


def test_write_non_ascii_layer_name(tmp_path):
    path = tmp_path / "output.svg"
    vpype_cli.execute(f"line 0 0 10 10 name 'Größe 線' write '{path}'")

    assert 'inkscape:label="Größe 線"' in path.read_text(encoding="utf-8")
    assert vpype_cli.execute(f"read '{path}'").layers[1].property("vp_name") == "Größe 線"


def test_write_read_non_ascii_pipe(tmp_path):
    """Piping must not depend on the encoding of the standard streams."""
    path = tmp_path / "output.svg"
    env = {**os.environ, "PYTHONUTF8": "0", "PYTHONIOENCODING": "cp1252"}
    vpype_cmd = [sys.executable, "-m", "vpype_cli"]

    svg = subprocess.run(
        [*vpype_cmd, *"line 0 0 10 10 name Größe-Á-線 write -f svg -".split()],
        env=env,
        stdout=subprocess.PIPE,
        check=True,
    ).stdout
    assert 'inkscape:label="Größe-Á-線"' in svg.decode("utf-8")

    subprocess.run(
        [*vpype_cmd, "read", "-", "write", str(path)], env=env, input=svg, check=True
    )
    assert vpype_cli.execute(f"read '{path}'").layers[1].property("vp_name") == "Größe-Á-線"


def test_read_stdin_declared_encoding(monkeypatch):
    svg = """<?xml version="1.0" encoding="ISO-8859-1"?>
<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100"
     xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape">
  <g inkscape:groupmode="layer" inkscape:label="Größe">
    <line x1="0" y1="0" x2="10" y2="10" stroke="black"/>
  </g>
</svg>"""
    stdin = io.TextIOWrapper(io.BytesIO(svg.encode("latin-1")), encoding="utf-8")
    monkeypatch.setattr("sys.stdin", stdin)

    assert vpype_cli.execute("read -").layers[1].property("vp_name") == "Größe"


def test_write_set_date(capsys):
    vpype_cli.execute("line 0 0 10 10 write -f svg -")
    output = capsys.readouterr().out
    assert "<dc:date>" in output


def test_write_dont_set_date(capsys):
    vpype_cli.execute("line 0 0 10 10 write -f svg --dont-set-date -")
    output = capsys.readouterr().out
    assert "<dc:date>" not in output


@pytest.mark.parametrize("page_size", ["300x200", "200x300"])
def test_write_landscape(capsys, page_size):
    """`write --landscape` rotates the provided page size only if it is in portrait"""
    vpype_cli.execute(f"line 0 0 10 10 write -p {page_size} --landscape -f svg -")
    svg = io.StringIO(capsys.readouterr().out)
    doc = vp.read_multilayer_svg(svg, quantization=0.1)

    assert doc.page_size == pytest.approx((300, 200), abs=1e-3)


@pytest.mark.parametrize("page_size_cmd", ["", "pagesize a4"])
def test_write_page_size_tight(capsys, page_size_cmd):
    """`write --page-size tight` fits the SVG to the geometries, overriding the page size"""
    vpype_cli.execute(f"rect 100 200 300 150 {page_size_cmd} write -p tight -f svg -")
    svg = io.StringIO(capsys.readouterr().out)
    doc = vp.read_multilayer_svg(svg, quantization=0.1, crop=False)

    assert doc.page_size == pytest.approx((300, 150), abs=1e-3)
    assert doc.bounds() == pytest.approx((0, 0, 300, 150), abs=1e-3)


@pytest.mark.parametrize(
    ("write_args", "page_size", "bounds"),
    [
        ("", (300, 150), (0, 0, 300, 150)),
        ("-p 400x500", (400, 500), (100, 200, 400, 350)),
    ],
)
def test_write_after_pagesize_tight(capsys, write_args, page_size, bounds):
    """`pagesize tight` has the same effect as `write -p tight`, unless overridden"""
    vpype_cli.execute(f"rect 100 200 300 150 pagesize tight write {write_args} -f svg -")
    svg = io.StringIO(capsys.readouterr().out)
    doc = vp.read_multilayer_svg(svg, quantization=0.1, crop=False)

    assert doc.page_size == pytest.approx(page_size, abs=1e-3)
    assert doc.bounds() == pytest.approx(bounds, abs=1e-3)


_PAGE_SIZE_EXAMPLES = [
    (
        """<?xml version="1.0"?><svg>
            <line x1="0" y1="0" x2="10" y2="10" fill="red" />
        </svg>""",
        (None, None),
        (1000.0, 1000.0),
    ),
    (
        """<?xml version="1.0"?><svg viewBox="0 0 900 800">
            <line x1="0" y1="0" x2="10" y2="10" fill="red" />
        </svg>""",
        (None, None),
        (900.0, 800.0),
    ),
    (
        """<?xml version="1.0"?><svg viewBox="0 0 900 800">
            <line x1="0" y1="0" x2="10" y2="10" fill="red" />
        </svg>""",
        (700, 600),
        (700.0, 600.0),
    ),
    (
        """<?xml version="1.0"?><svg width="500" height="300">
            <line x1="0" y1="0" x2="10" y2="10" fill="red" />
        </svg>""",
        (700, 650),
        (500, 300),
    ),
    (
        """<?xml version="1.0"?><svg width="500" height="300">
            <line x1="0" y1="0" x2="10" y2="10" fill="red" />
        </svg>""",
        (None, None),
        (500, 300),
    ),
    (
        """<?xml version="1.0"?><svg width="500" height="300" viewBox="0 0 600 750">
            <line x1="0" y1="0" x2="10" y2="10" fill="red" />
        </svg>""",
        (700, 600),
        (500, 300),
    ),
    (
        """<?xml version="1.0"?><svg width="500" height="300" viewBox="0 0 600 750">
            <line x1="0" y1="0" x2="10" y2="10" fill="red" />
        </svg>""",
        (None, None),
        (500, 300),
    ),
]


@pytest.mark.parametrize(["svg", "default", "target"], _PAGE_SIZE_EXAMPLES)
def test_read_command_page_size(
    tmp_path, svg: str, default: tuple[float, float], target: tuple[float, float]
):
    path = _write_svg_file(tmp_path, svg)
    args = ""
    if default[0] is not None and default[1] is not None:
        args += f"--display-size {default[0]:.3f}x{default[1]:.3f} "
        if default[0] > default[1]:
            args += "--display-landscape"
    doc = vpype_cli.execute(f"read {args} '{path}'")

    assert doc.page_size == pytest.approx(target)


@pytest.mark.parametrize(["svg", "default", "target"], _PAGE_SIZE_EXAMPLES)
def test_read_multilayer_svg_default_page_size(
    tmp_path, svg: str, default: tuple[float, float], target: tuple[float, float]
):
    path = _write_svg_file(tmp_path, svg)
    doc = vp.read_multilayer_svg(
        path, quantization=0.1, default_width=default[0], default_height=default[1]
    )

    assert doc.page_size == pytest.approx(target)


@pytest.mark.parametrize(["svg", "default", "target"], _PAGE_SIZE_EXAMPLES)
def test_read_svg_default_page_size(
    tmp_path, svg: str, default: tuple[float, float], target: tuple[float, float]
):
    path = _write_svg_file(tmp_path, svg)
    _, width, height = vp.read_svg(
        path, quantization=0.1, default_width=default[0], default_height=default[1]
    )

    assert (width, height) == pytest.approx(target)


@pytest.mark.parametrize(["svg", "default", "target"], _PAGE_SIZE_EXAMPLES)
def test_read_svg_by_attributes_default_page_size(
    tmp_path, svg: str, default: tuple[float, float], target: tuple[float, float]
):
    path = _write_svg_file(tmp_path, svg)
    doc = vp.read_svg_by_attributes(
        path,
        quantization=0.1,
        attributes=["fill"],
        default_width=default[0],
        default_height=default[1],
    )

    assert doc.page_size == pytest.approx(target)


@pytest.mark.parametrize(
    "target",
    ['<line id="t" x1="0" y1="0" x2="5" y2="5"/>', '<g id="t"><path d="M0,0 L5,5"/></g>'],
)
def test_read_top_level_use(target):
    svg = f"""<?xml version="1.0"?><svg width="500" height="300"
       xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">
       <defs>{target}</defs>
       <use xlink:href="#t" x="10"/>
       <g id="layer2"><use xlink:href="#t" x="20"/></g>
    </svg>"""

    doc = vp.read_multilayer_svg(io.StringIO(svg), 0.4)
    assert doc.ids() == {1, 2}
    assert [line.tolist() for line in doc.layers[1]] == [[10, 15 + 5j]]
    assert [line.tolist() for line in doc.layers[2]] == [[20, 25 + 5j]]


def test_read_layer_id_extraction():
    from vpype.io import _extract_digit_group

    assert _extract_digit_group("") is None
    assert _extract_digit_group("layer") is None
    assert _extract_digit_group("11layer") == "11"
    assert _extract_digit_group("11layer332") == "11"
    assert _extract_digit_group("lay11er332") == "11"
    assert _extract_digit_group("layer332") == "332"


@pytest.mark.parametrize(
    ("attr", "exp"),
    [
        ("", 1),
        ('id="5"', 5),
        ('id="56adf5"', 56),
        ('id="asdf53adf5"', 53),
        ('inkscape:label="5" id="6"', 5),
        ('inkscape:label="hello" id="world6"', 6),
        ('inkscape:label="47hello25" id="world6"', 47),
    ],
)
def test_read_layer_id_from_svg(attr, exp):
    svg = f"""<?xml version="1.0"?><svg width="500" height="300"
    xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape">
        <g {attr}>
                <line x1="0" y1="0" x2="10" y2="10" fill="red" />
        </g>
    </svg>"""

    doc = vp.read_multilayer_svg(io.StringIO(svg), 0.1)
    assert doc.layers.keys() == {exp}
    assert len(doc.layers[exp]) == 1


def _multi_group_svg(attrs: list[str]) -> str:
    """Build a SVG with one single-line group per item in *attrs*."""
    groups = "\n".join(
        f'<g {attr}><line x1="0" y1="0" x2="{10 + 10 * i}" y2="10" /></g>'
        for i, attr in enumerate(attrs)
    )
    return f"""<?xml version="1.0"?><svg width="500" height="300"
    xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape">{groups}</svg>"""


@pytest.mark.parametrize(
    ("attrs", "exp"),
    [
        # distinct labels take priority over the `id` attribute (here deliberately off-by-one,
        # as Inkscape numbers it)
        (['inkscape:label="1" id="layer0"', 'inkscape:label="2" id="layer1"'], {1, 2}),
        # groups sharing the same label (e.g. as produced by the `splitdist` command) must not
        # be merged: the label is ignored and the (distinct) `id` attribute used instead
        (
            [
                'inkscape:label="2" id="layer2"',
                'inkscape:label="2" id="layer4"',
                'inkscape:label="2" id="layer5"',
            ],
            {2, 4, 5},
        ),
        # ditto, for labels colliding only because 0 is remapped to 1
        (['inkscape:label="0" id="layer7"', 'inkscape:label="1" id="layer9"'], {7, 9}),
        # a group whose label has no digits falls back on its own `id` attribute, without
        # discarding the (non-colliding) labels of the other groups
        (['inkscape:label="Pen 3" id="g5"', 'inkscape:label="hello" id="g8"'], {3, 8}),
        # ditto for a group with no label at all, as found in Inkscape files whose top-level
        # groups are not all layers
        (
            [
                'inkscape:groupmode="layer" inkscape:label="Pen 1" id="layer1"',
                'inkscape:groupmode="layer" inkscape:label="Pen 3" id="layer2"',
                'inkscape:groupmode="layer" inkscape:label="Pen 5" id="layer3"',
                'id="g100"',
            ],
            {1, 3, 5, 100},
        ),
        # when neither the labels nor the `id`s are distinct, the appearing order is used
        (['inkscape:label="a" id="layer2"', 'inkscape:label="a" id="layer2"'], {1, 2}),
        # the `id` attribute is used even when it is not of the `layer{N}` form written by
        # vpype, so colliding labels may yield surprising (though distinct) layer IDs
        (
            ['inkscape:label="Pen 2" id="layer1"', 'inkscape:label="Pen 2" id="g8472"'],
            {1, 8472},
        ),
        # lacking digits altogether, the appearing order is used
        (["", 'id="foo"'], {1, 2}),
    ],
)
def test_read_layer_id_multiple_groups(attrs, exp):
    doc = vp.read_multilayer_svg(io.StringIO(_multi_group_svg(attrs)), 0.1)

    assert doc.layers.keys() == exp
    assert all(len(lc) == 1 for lc in doc.layers.values())


def test_read_layer_id_colliding_labels_preserve_layer_names():
    # Falling back on the `id` attribute must not affect the layer names, which are still taken
    # from the `inkscape:label` attribute.
    doc = vp.read_multilayer_svg(
        io.StringIO(
            _multi_group_svg(
                ['inkscape:label="2" id="layer4"', 'inkscape:label="2" id="layer5"']
            )
        ),
        0.1,
    )

    assert {lid: lc.property(vp.METADATA_FIELD_NAME) for lid, lc in doc.layers.items()} == {
        4: "2",
        5: "2",
    }


def test_read_layer_id_empty_group_consumes_appearing_order():
    # An empty group is not imported, but still counts towards the appearing order used as
    # last-resort layer ID.
    svg = """<?xml version="1.0"?><svg width="500" height="300"
    xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape">
        <g id="a"></g>
        <g id="b"><line x1="0" y1="0" x2="10" y2="10" /></g>
        <g id="c"><line x1="0" y1="0" x2="20" y2="20" /></g>
    </svg>"""

    doc = vp.read_multilayer_svg(io.StringIO(svg), 0.1)
    assert doc.layers.keys() == {2, 3}


def test_read_layer_id_colliding_labels_merge_with_top_level_paths():
    # Top-level paths are imported in layer 1. A group falling back on an `id` attribute which
    # resolves to layer 1 must be merged into it, as it would be with any other ID source.
    svg = """<?xml version="1.0"?><svg width="500" height="300"
    xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape">
        <line x1="0" y1="0" x2="5" y2="5" />
        <g inkscape:label="2" id="layer1"><line x1="0" y1="0" x2="10" y2="10" /></g>
        <g inkscape:label="2" id="layer3"><line x1="0" y1="0" x2="20" y2="20" /></g>
    </svg>"""

    doc = vp.read_multilayer_svg(io.StringIO(svg), 0.1)
    assert doc.layers.keys() == {1, 3}
    assert len(doc.layers[1]) == 2
    assert len(doc.layers[3]) == 1


def test_splitdist_write_read_roundtrip(tmp_path):
    # Regression test: `splitdist` spreads a layer over several new layers that all inherit its
    # name. When that name contains a digit (e.g. "2", as obtained by reading a layer labelled
    # "2"), writing and reading back must preserve the layers as distinct rather than merging
    # them via their (colliding) `inkscape:label`.
    path = str(tmp_path / "split.svg")
    before = vpype_cli.execute(
        f"random -n 100 -a 10cm 10cm name 2 splitdist 1cm write {path}", global_opt="--seed 0"
    )
    assert len(before.layers) > 1

    after = vpype_cli.execute(f"read {path}")
    assert len(after.layers) == len(before.layers)
    assert sum(len(lc) for lc in after.layers.values()) == sum(
        len(lc) for lc in before.layers.values()
    )
    assert after.length() == pytest.approx(before.length())
