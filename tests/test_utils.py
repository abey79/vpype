from __future__ import annotations

import pytest

import vpype as vp


@pytest.mark.parametrize(
    "lf rt".split(),
    [
        ("10cm", "1e-1m"),
        ("10cm", "100mm"),
        ("1km", "1000m"),
        ("1km", "+1e+6mm"),
        ("1km", "100000cm"),
        ("6in", ".5ft"),
        ("-18in", "-.5yd"),
        ("1mi", "63360in"),
        ("69in", "69inch"),
    ],
)
def test_convert_length(lf, rt):
    assert vp.convert_length(lf) == pytest.approx(vp.convert_length(rt))


def test_convert_length_fail():
    with pytest.raises(ValueError):
        vp.convert_length("invalid")

    with pytest.raises(ValueError):
        vp.convert_length("")

    with pytest.raises(ValueError):
        vp.convert_length("3in3")


def test_format_length():
    assert vp.format_length(1_000.12345657, "metric") == "26.461599788414585cm"
    assert vp.format_length(1_000.12345657, "metric", False) == "26.462cm"
    assert vp.format_length(1_000_000.12345657, "metric", False) == "264.583m"
    assert vp.format_length(0.12345657, "metric", False) == "0.03266mm"

    assert vp.format_length(1_000.12345657, "imperial") == "10.417952672604168in"
    assert vp.format_length(1_000_000.12345657, "imperial") == "868.055662722717ft"
    assert vp.format_length(10_000.12345657, "imperial") == "8.680662722717013ft"

    assert vp.format_length(1_000_000.12345657, "mm") == "264583.36599788413mm"


@pytest.mark.parametrize(
    "length unit_system expected".split(),
    [
        ("0in", "imperial", "0in"),
        ("12in", "imperial", "12.000in"),
        ("35in", "imperial", "35.000in"),
        ("36in", "imperial", "3.000ft"),
        ("5279ft", "imperial", "5279.000ft"),
        ("5280ft", "imperial", "1.000mi"),
        ("0mm", "metric", "0mm"),
        ("9mm", "metric", "9.000mm"),
        ("10mm", "metric", "1.000cm"),
        ("1cm", "metric", "1.000cm"),
        ("99cm", "metric", "99.000cm"),
        ("100cm", "metric", "1.000m"),  # 0.9999999999999999m due to rounding
        ("999m", "metric", "999.000m"),
        ("1000m", "metric", "1.000km"),
        ("-11in", "imperial", "-11.000in"),
        ("-36in", "imperial", "-3.000ft"),
        ("-0.05mm", "metric", "-0.05mm"),
    ],
)
def test_format_length_unit_choice(length, unit_system, expected):
    assert vp.format_length(vp.convert_length(length), unit_system, False) == expected


def test_format_length_zero():
    assert vp.format_length(0, "px") == "0.0px"


def test_format_length_fail():
    with pytest.raises(ValueError):
        vp.format_length(50, "au")


@pytest.mark.parametrize(
    "name size".split(),
    [
        ("letter", "8.5inx11in"),
        ("legal", "8.5inx14in"),
        ("executive", "7.25inx10.5in"),
        ("tabloid", "11inx17in"),
    ],
)
def test_convert_page_size_us_formats(name, size):
    assert vp.convert_page_size(name) == pytest.approx(vp.convert_page_size(size))
