from __future__ import annotations

import numpy as np
import pytest

import vpype as vp


@pytest.mark.parametrize("quantization", [0.01, 0.1, 1, 10, 100])
def test_circle_quantization(quantization):
    line = vp.circle(0, 0, 10, quantization)

    assert np.max(np.abs(np.diff(line))) < quantization


@pytest.mark.parametrize("quantization", [0.01, 0.1, 1, 10, 100])
def test_rect_quantization(quantization):
    line = vp.rect(0, 0, 300, 400, 3, 3, 3, 3, quantization)

    seg_len = np.abs(np.diff(line))
    assert np.max(seg_len[seg_len < 100]) < quantization


@pytest.mark.parametrize(
    ["size", "radii", "scaled_radii"],
    [
        # radii too large for the top, right, bottom, and left side, respectively
        ((10, 20), (8, 8, 2, 2), (5, 5, 2, 2)),
        ((20, 10), (2, 8, 8, 2), (2, 5, 5, 2)),
        ((10, 20), (2, 2, 8, 8), (2, 2, 5, 5)),
        ((20, 10), (8, 2, 2, 8), (5, 2, 2, 5)),
    ],
)
def test_rect_radii_larger_than_side(size, radii, scaled_radii):
    line = vp.rect(0, 0, *size, *radii)

    assert np.allclose(line, vp.rect(0, 0, *size, *scaled_radii))


def test_arc():
    vp.arc(0, 0, 4, 47.90087728876629, 60.80551044388678, 0.05)


@pytest.mark.parametrize(
    ("start", "stop"),
    [
        (0, 360),
        (90, 450),
        (-180, 180),
        (360, 0),
        (0, -360),
        (45, 765),
        # not exactly 360 degrees apart because of rounding errors
        (152.2, 512.2),
        (36, 396.00000000000006),
    ],
)
def test_arc_full_turn(start, stop):
    line = vp.arc(1, 2, 4, 3, start, stop, 100)

    # `quantization` is large, so the arc has the minimum of 3 segments
    angles = np.radians(start + np.array([0, 120, 240, 360]))
    assert np.allclose(line, 1 + 2j + 4 * np.cos(angles) - 3j * np.sin(angles))
    assert line[0] == line[-1]


@pytest.mark.parametrize("angle", [0, 45, -90, 360])
def test_arc_identical_angles(angle):
    with pytest.raises(ValueError, match="must have different values"):
        vp.arc(0, 0, 1, 1, angle, angle)
