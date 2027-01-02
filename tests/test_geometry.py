from __future__ import annotations

import numpy as np
import pytest

import vpype as vp

# noinspection PyProtectedMember
from vpype.geometry import _interpolate_crop


def test_reloop_small():
    line = np.array([3, 3], dtype=complex)
    assert np.all(vp.reloop(line, 0) == line)
    assert np.all(vp.reloop(line, 1) == line)


def test_reloop():
    line = np.array([0, 1, 2, 3, 0.2], dtype=complex)
    assert np.all(vp.reloop(line, 2) == np.array([2, 3, 0.1, 1, 2], dtype=complex))
    assert np.all(vp.reloop(line, 0) == np.array([0.1, 1, 2, 3, 0.1], dtype=complex))
    assert np.all(vp.reloop(line, 4) == np.array([0.1, 1, 2, 3, 0.1], dtype=complex))


@pytest.mark.parametrize(
    ["line", "step", "expected"],
    [
        ([0, 10], 1, [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10]),
        ([0, 1, 3, 10], 1, [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10]),
        ([0, 1j, 3j, 10j], 1, [0, 1j, 2j, 3j, 4j, 5j, 6j, 7j, 8j, 9j, 10j]),
        ([0, 10], 10, [0, 10]),
        ([0, 10], 1.01, [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10]),
        ([0, 1, 1 + 1j, 1j, 0], 0.5, [0, 0.5, 1, 1 + 0.5j, 1 + 1j, 0.5 + 1j, 1j, 0.5j, 0]),
        # corners are kept, whether or not the sides are multiples of the step
        ([0, 3, 3 + 3j, 3j, 0], 2, [0, 1.5, 3, 3 + 1.5j, 3 + 3j, 1.5 + 3j, 3j, 1.5j, 0]),
        ([0, 3, 3 + 3j, 3j, 0], 100, [0, 3, 3 + 3j, 3j, 0]),
        # zero-length lines are kept
        ([5 + 5j, 5 + 5j], 1, [5 + 5j, 5 + 5j]),
    ],
)
def test_interpolate(line, step, expected):
    result = vp.interpolate(np.array(line, dtype=complex), step)
    assert len(result) == len(expected)
    assert np.all(np.isclose(result, np.array(expected, dtype=complex)))


def test_interpolate_crop():
    assert _interpolate_crop(5, 10, 7, axis=0) == 7
    assert _interpolate_crop(0, 10 + 10j, 5, axis=0) == 5 + 5j
    assert _interpolate_crop(0, 10 + 20j, 8, axis=1) == 4 + 8j


@pytest.mark.parametrize(
    ["line", "expected"],
    [
        ([-1, -2, -3], []),
        ([1, 2, 3], [[1, 2, 3]]),
        ([1j, 2j, 3j], [[1j, 2j, 3j]]),
        ([1 + 1j, 2 + 2j, 3 + 3j], [[1 + 1j, 2 + 2j, 3 + 3j]]),
        ([1, 2, 3, -1, -1, 4, 3], [[1, 2, 3, 0], [0, 4, 3]]),
        ([1, 2, 3, -1, -1, 4, 3, -1], [[1, 2, 3, 0], [0, 4, 3, 0]]),
        ([-1, 1, 2, 3, -1, -1, 4, 3, -1], [[0, 1, 2, 3, 0], [0, 4, 3, 0]]),
        ([-1, 1, 2, 3, 4, 3, -1], [[0, 1, 2, 3, 4, 3, 0]]),
        (
            [-1 + 5j, 1 + 5j, 2 + 5j, 3 + 5j, -1 + 5j, -1 + 5j, 4 + 5j, 3 + 5j, -1 + 5j],
            [[+5j, 1 + 5j, 2 + 5j, 3 + 5j, +5j], [+5j, 4 + 5j, 3 + 5j, +5j]],
        ),
        ([-1, 1], [[0, 1]]),
        ([1, -1], [[1, 0]]),
        ([-1, 0], []),
        ([-1, 0, 1], [[0, 1]]),
        ([0, 1j], [[0, 1j]]),
    ],
)
def test_crop_half_plane_x_gt_0(line, expected):
    result = vp.crop_half_plane(
        np.array(line, dtype=complex), loc=0, axis=0, keep_smaller=False
    )

    assert len(result) == len(expected)
    for res, exp in zip(result, expected):
        assert np.all(res == np.array(exp, dtype=complex))


@pytest.mark.parametrize(
    ["line", "expected"],
    [
        ([0, 1 + 1j], [[0, 1 + 1j]]),
        ([0, 1, 1 + 1j, 1j, 0], [[0, 1, 1 + 1j, 1j, 0]]),
        ([-1 - 1j, 2 + 2j], [[0, 1 + 1j]]),
        ([-1 - 1j, 0.5 + 0.5j, 2 - 1j], [[0, 0.5 + 0.5j, 1]]),
        (
            [-1 - 1j, 0.5 + 0.5j, 2 - 1j, 2 + 2j, 0.5 + 0.5j, -1 + 2j],
            [[0, 0.5 + 0.5j, 1], [1 + 1j, 0.5 + 0.5j, 1j]],
        ),
    ],
)
def test_crop_unit_square(line, expected):
    result = vp.crop(np.array(line, dtype=complex), 0, 0, 1, 1)

    assert len(result) == len(expected)
    for res, exp in zip(result, expected):
        assert np.all(res == np.array(exp, dtype=complex))


def test_is_closed():
    assert vp.is_closed(np.array([0, 1, 2j, 0]), tolerance=0.1)
    assert vp.is_closed(np.array([0, 1, 2j, 0.1]), tolerance=0.1)
    assert not vp.is_closed(np.array([0, 1, 2j, 0.1]), tolerance=0.099)


@pytest.mark.parametrize(
    ("line", "length"),
    [
        ([1j], 0),
        ([0, 1j], 1),
        ([0, 1j, 1j + 2], 3),
        ([0, 100, 100 + 100j], 200),
        ([], 0),
        ([1000j, 1001j], 1),
    ],
)
def test_line_length(line, length):
    assert vp.line_length(np.array(line, dtype=complex)) == length


def _round_corners(points, radius, angle=30.0, quantization=0.1, tolerance=0.01):
    return vp.round_corners(
        np.array(points, dtype=complex),
        radius,
        angle=angle,
        quantization=quantization,
        tolerance=tolerance,
    )


def _distances_to(points, center):
    return np.abs(np.array(points) - center)


def test_round_corners_right_angle():
    line = _round_corners([0, 10, 10 + 10j], 2)

    assert line[0] == 0
    assert line[-1] == 10 + 10j
    assert _distances_to(line[1:-1], 8 + 2j) == pytest.approx(2, rel=1e-3)
    assert line[1] == pytest.approx(8)
    assert line[-2] == pytest.approx(10 + 2j)
    assert np.max(np.abs(np.diff(line[1:-1]))) <= 0.1


@pytest.mark.parametrize("start", range(4))
def test_round_corners_closed(start):
    square = np.roll([0, 10, 10 + 10j, 10j], -start)
    line = _round_corners([*square, square[0]], 2)

    assert line[0] == line[-1]
    assert vp.line_length(line) == pytest.approx(4 * 6 + 2 * np.pi * 2, rel=1e-3)
    # all points are on the arcs, including both ends of each straight side
    centers = np.array([2 + 2j, 8 + 2j, 8 + 8j, 2 + 8j])
    distances = np.min(np.abs(line[:, None] - centers), axis=1)
    assert distances == pytest.approx(2, rel=1e-3)
    for point in [2, 8, 10 + 2j, 10 + 8j, 8 + 10j, 2 + 10j, 8j, 2j]:
        assert np.min(_distances_to(line, point)) == pytest.approx(0, abs=1e-9)


def test_round_corners_closed_seam_not_on_corner():
    line = _round_corners([5, 10, 10 + 10j, 10j, 0, 5], 2)

    assert line[0] == line[-1]
    assert vp.line_length(line) == pytest.approx(4 * 6 + 2 * np.pi * 2, rel=1e-3)


def test_round_corners_radius_limited_by_neighboring_corner():
    # the corners share the 2-long segment, but the end of the path can be used fully
    line = _round_corners([0, 10, 10 + 2j, 20 + 2j], 5)
    assert line[1] == pytest.approx(9)
    assert line[-2] == pytest.approx(11 + 2j)

    line = _round_corners([0, 10, 10 + 2j], 5)
    assert line[1] == pytest.approx(8)
    assert line[-1] == 10 + 2j


def test_round_corners_next_to_curve():
    # the arc must extend past the first segment of the curve, which is 0.08 long
    curve = 10 * np.exp(1j * np.linspace(0, np.pi / 2, 200)) - 10
    line = _round_corners([-10, *curve], 2)

    assert np.min(_distances_to(line, 0)) == pytest.approx(2 * (np.sqrt(2) - 1), rel=0.2)


@pytest.mark.parametrize(
    ("points", "kwargs"),
    [
        ([], {}),
        ([0, 10], {}),
        ([1, 1], {}),  # dot
        ([0, 10, 0], {}),  # U-turn
        ([0, 10, 0], {"tolerance": 0}),
        ([0, 10, 20 + 5j], {}),  # turns by less than 30°
        ([0, 10, 10 + 10j], {"angle": 100}),
        ([0, 10, 10 + 10j], {"tolerance": 1}),  # would move the path by 0.83
        (vp.circle(0, 0, 10, quantization=0.5), {}),
        ([1, 1, 1], {}),
        ([0, 1, 1, 0, 0], {}),
    ],
)
def test_round_corners_untouched(points, kwargs):
    assert np.array_equal(_round_corners(points, 2, **kwargs), np.array(points))


@pytest.mark.parametrize("reverse", [False, True])
def test_round_corners_finely_sampled_sides(reverse):
    """Segments shorter than the tolerance must be preserved next to corners."""
    corners = np.array([0, 10, 10 + 10j, 20 + 10j])
    line = vp.interpolate(corners, 0.025)  # hits the corners exactly
    if reverse:
        line = line[::-1]
    result = _round_corners(line, 2, tolerance=0.05)

    assert vp.line_length(result) == pytest.approx(30 - 2 * (4 - np.pi), rel=1e-3)
    for corner in corners[1:3]:
        assert np.min(_distances_to(result, corner)) == pytest.approx(
            2 * (np.sqrt(2) - 1), rel=1e-2
        )


def test_round_corners_ignores_small_steps():
    """Small gaps, e.g. from `linemerge`, don't prevent a corner from being rounded."""
    line = _round_corners([0, 10, 10.005 + 0.005j, 10 + 10j], 2)
    assert np.min(_distances_to(line, 10)) == pytest.approx(2 * (np.sqrt(2) - 1), abs=0.02)


def test_round_corners_ignores_small_spikes():
    line = _round_corners([0, 10, 10 + 0.005j, 10, 10 + 10j], 2)
    assert np.array_equal(line, _round_corners([0, 10, 10 + 10j], 2))


def test_round_corners_nearly_closed_through_start():
    """The path goes through its starting point just before its end."""
    line = _round_corners([0, 10, 10 + 10j, 0, 0.005], 2)
    expected = _round_corners([0, 10, 10 + 10j, 0], 2)

    assert line[0] == line[-1]
    # the seam may be on a different corner
    assert np.sort_complex(line[1:]) == pytest.approx(np.sort_complex(expected[1:]))
