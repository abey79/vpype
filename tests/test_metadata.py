from __future__ import annotations

import pytest
import svgelements

import vpype as vp


def test_metadata_color():
    assert vp.Color() == vp.Color(red=0, green=0, blue=0, alpha=255)
    assert vp.Color(255, 0, 255) == vp.Color(red=255, green=0, blue=255, alpha=255)
    assert vp.Color(255, 0, 255, 128) == vp.Color(red=255, green=0, blue=255, alpha=128)
    assert vp.Color(vp.Color("red")) == vp.Color(red=255, green=0, blue=0, alpha=255)
    assert vp.Color("blue") == vp.Color(red=0, green=0, blue=255, alpha=255)
    assert vp.Color(svgelements.Color("#0f0")) == vp.Color(red=0, green=255, blue=0, alpha=255)


@pytest.mark.parametrize(
    ["css", "expected"],
    [
        ("rgb(93.333% 92.941% 91.373% / 0.39216)", vp.Color(238, 237, 233, 100)),
        ("rgb(255 0 128)", vp.Color(255, 0, 128, 255)),
        ("rgb(100% 0% 50% / 50%)", vp.Color(255, 0, 128, 128)),
        ("rgba(0 0 255 / 1)", vp.Color(0, 0, 255, 255)),
        ("hsl(120 100% 50%)", vp.Color(0, 255, 0, 255)),
        ("hsl(-120deg 100% 25% / 0.5)", vp.Color(0, 0, 128, 128)),
        ("hsla(390 50% 25% / 50%)", vp.Color(96, 64, 32, 128)),
    ],
)
def test_metadata_color_css_space_syntax(css, expected):
    assert vp.Color(css) == expected
