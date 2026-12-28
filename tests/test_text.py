from __future__ import annotations

import pytest

import vpype as vp
from vpype.text import _word_wrap
from vpype_viewer import ImageRenderer, UnitType

# noinspection SpellCheckingInspection
LOREM = (
    "Lorem ipsum dolor sit amet, consectetur adipiscing elit, sed do eiusmod tempor "
    "incididunt ut labore et dolore magna aliqua. Ut enim ad minim veniam, quis nostrud "
    "exercitation ullamco laboris nisi ut aliquip ex ea commodo consequat. "
    "Semper quis lectus nulla at volutpat. Nibh tortor id aliquet lectus.\n"
    "\n"
    "Ultrices sagittis orci a scelerisque purus semper eget duis at. Ultrices vitae auctor eu "
    "augue ut lectus.\n"
    "Interdum velit euismod in pellentesque massa placerat duis ultricies lacus. Morbi quis "
    "commodo odio aenean sed adipiscing diam. Risus nec feugiat in fermentum posuere urna nec "
    "tincidunt."
)


def test_text_unknown_font():
    with pytest.raises(ValueError):
        vp.text_line("Hello", "unknown font")

    with pytest.raises(ValueError):
        vp.text_block("Hello world", 500, font_name="unknown font")


def test_text_unknown_align():
    with pytest.raises(ValueError):
        vp.text_line("Hello", align="wild")

    with pytest.raises(ValueError):
        vp.text_block("Hello", 500, align="wild")


def test_text_unicode_ok():
    vp.text_line("hello 😂 world")


@pytest.mark.parametrize("indent", ["", " ", "    "])
def test_text_block_wraps_indented_text(indent):
    text = "Hello world this is some longer text that needs wrapping"
    for width in range(100, 500, 10):
        bounds = vp.text_block(indent + text, width).bounds()
        assert bounds is not None
        assert bounds[2] <= width


def test_text_block_indented_long_word():
    # a word that is too long for the width stays on the line of its indentation
    word = vp.text_block("wrapping", 10)
    indented = vp.text_block("  wrapping", 10)
    assert indented.bounds()[1::2] == word.bounds()[1::2]
    assert indented.bounds()[0] > word.bounds()[0]


@pytest.mark.parametrize(
    ["text", "width", "expected"],
    [
        ("  about", 4, ["  about"]),  # "about" cannot be hyphenated
        ("  wrapping", 7, ["  wrap-", "ping\n"]),
    ],
)
def test_word_wrap_hyphenates_indented_word(text, width, expected):
    assert _word_wrap(text, width, "en", len) == expected


@pytest.mark.requires_gl
@pytest.mark.parametrize("font_name", ["timesg", "futural", "gothiceng"])
@pytest.mark.parametrize(
    ["align", "line_spacing", "justify"],
    [
        ("left", 1, False),
        ("left", 1, True),
        ("center", 1, False),
        ("right", 1, False),
        ("left", 2, False),
    ],
)
def test_text_block_render(assert_image_similarity, font_name, align, line_spacing, justify):
    doc = vp.Document()
    doc.add(
        vp.text_block(
            LOREM,
            500,
            font_name,
            size=18,
            align=align,
            line_spacing=line_spacing,
            justify=justify,
        )
    )

    # the X coordinate is chosen such as not to yield an integer screen-space coordinate, which
    # leads to unpredictable, half-pixel rounding errors
    doc[1].append(vp.line(500.1, -20, 500.1, 500))
    renderer = ImageRenderer((1024, 1024))
    renderer.engine.document = doc
    renderer.engine.show_rulers = True
    renderer.engine.unit_type = UnitType.PIXELS
    renderer.engine.origin = (-20, -20)
    renderer.engine.scale = 1.8
    assert_image_similarity(renderer.render(), max_bad_pixels=4000)
