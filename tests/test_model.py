from __future__ import annotations

import copy
import sys
from collections.abc import Iterable, Sequence

import numpy as np
import pytest
from shapely.geometry import LinearRing, LineString, MultiLineString, Point

import vpype as vp
from vpype import Document, LineCollection

from .utils import line_collection_contains

LINE_COLLECTION_TWO_LINES = [
    LineCollection([[0, 1 + 1j], [2 + 2j, 3 + 3j, 4 + 4j]]),
    [[0, 1 + 1j], [2 + 2j, 3 + 3j, 4 + 4j]],
    ([0, 1 + 1j], [2 + 2j, 3 + 3j, 4 + 4j]),
    ((0, 1 + 1j), (2 + 2j, 3 + 3j, 4 + 4j)),
    MultiLineString([[(0, 0), (1, 1)], [(2, 2), (3, 3), (4, 4)]]),
]

LINE_COLLECTION_LINESTRING_LINEARRING = [
    LineString([(0, 0), (1, 1), (3, 5)]),
    LinearRing([(10, 10), (11, 41), (12, 12), (10, 10)]),
]

EMPTY_LINE_COLLECTION = [
    MultiLineString([[(0, 0), (1, 1)], [(2, 2), (3, 3), (4, 4)]]).intersection(
        Point(50, 50).buffer(1.0)
    ),  # this is an empty geometry
    LineString([(0, 0), (1, 1), (3, 5)]).intersection(Point(50, 50).buffer(1.0)),
    LinearRing([(10, 10), (11, 41), (12, 12), (10, 10)]).intersection(Point(0, 0).buffer(1)),
]


def _line_set_unoriented(lc: Iterable[Sequence[complex]]) -> set[tuple[complex, ...]]:
    """Set of lines with consistent flipping to ignore direction in comparison"""
    return {tuple(line if abs(line[0]) > abs(line[-1]) else reversed(line)) for line in lc}


def _line_set_oriented(lc: Iterable[Sequence[complex]]) -> set[tuple[complex, ...]]:
    """Set of lines without flipping"""
    return {tuple(line) for line in lc}


@pytest.mark.parametrize(
    "line_slice",
    [
        slice(None),
        slice(None, None, -1),
        slice(None, None, 2),
        slice(None, None, -2),
        slice(1, 2),
        slice(0, 0),
    ],
)
@pytest.mark.parametrize("writeable", [True, False])
def test_as_vector(line_slice, writeable):
    line = np.array([1 + 2j, 3 + 5j, 7 + 11j, 13 + 17j])[line_slice]
    line.flags.writeable = writeable

    vector = vp.as_vector(line)

    assert vector.shape == (len(line), 2)
    assert vector.flags.writeable == writeable
    np.testing.assert_array_equal(vector, np.column_stack((line.real, line.imag)))
    if len(line):
        assert np.shares_memory(line, vector)
        if writeable:
            vector[0] = [17, 19]
            assert line[0] == 17 + 19j
            line[-1] = 23 + 29j
            np.testing.assert_array_equal(vector[-1], [23, 29])


@pytest.mark.parametrize("dtype", [np.complex64, np.float64])
def test_as_vector_unsupported_dtype(dtype):
    with pytest.raises(ValueError):
        vp.as_vector(np.array([1, 2], dtype=dtype))


@pytest.mark.parametrize("lines", LINE_COLLECTION_TWO_LINES)
def test_line_collection_creation_two_lines(lines):
    lc = LineCollection(lines)
    assert len(lc) == 2
    assert np.all(lc[0] == np.array([0, 1 + 1j]))
    assert np.all(lc[1] == np.array([2 + 2j, 3 + 3j, 4 + 4j]))


@pytest.mark.parametrize("lines", LINE_COLLECTION_TWO_LINES)
def test_line_collection_extend_two_lines(lines):
    lc = LineCollection([(3, 3j)])
    lc.extend(lines)
    assert len(lc) == 3
    assert np.all(lc[0] == np.array([3, 3j]))
    assert np.all(lc[1] == np.array([0, 1 + 1j]))
    assert np.all(lc[2] == np.array([2 + 2j, 3 + 3j, 4 + 4j]))


@pytest.mark.parametrize("lines", LINE_COLLECTION_LINESTRING_LINEARRING)
def test_line_collection_creation_linestring_linearring(lines):
    lc = LineCollection(lines)
    assert len(lc) == 1


@pytest.mark.parametrize("lines", EMPTY_LINE_COLLECTION)
def test_line_collection_creation_empty(lines):
    lc = LineCollection(lines)
    assert len(lc) == 0


# noinspection PyTypeChecker
@pytest.mark.parametrize(
    "lines",
    LINE_COLLECTION_TWO_LINES + LINE_COLLECTION_LINESTRING_LINEARRING + EMPTY_LINE_COLLECTION,
)
def test_extend_same_as_init(lines):
    lc1 = LineCollection(lines)
    lc2 = LineCollection()
    lc2.extend(lines)

    assert len(lc1) == len(lc2)
    for l1, l2 in zip(lc1, lc2):
        assert np.all(l1 == l2)


@pytest.mark.parametrize(
    "line",
    [
        LineString([(4, 3), (5, 0), (10, 10), (0, 5)]),
        np.array([4 + 3j, 5, 10 + 10j, 5j]),
        [4 + 3j, 5, 10 + 10j, 5j],
    ],
)
def test_line_collection_append(line):
    lc = LineCollection()
    lc.append(line)
    assert len(lc) == 1
    assert np.all(lc[0] == np.array([4 + 3j, 5, 10 + 10j, 5j]))


@pytest.mark.parametrize(
    "line",
    [
        LinearRing([(4, 3), (5, 0), (10, 10), (0, 5)]),
        LinearRing([(4, 3), (5, 0), (10, 10), (0, 5), (4, 3)]),
    ],
)
def test_line_collection_append_linearring(line):
    lc = LineCollection()
    lc.append(line)
    assert len(lc) == 1
    assert np.all(lc[0] == np.array([4 + 3j, 5, 10 + 10j, 5j, 4 + 3j]))


def test_line_collection_bounds():
    lc = LineCollection([(-10, 10), (-10j, 10j)])
    assert lc.width() == 20
    assert lc.height() == 20
    assert lc.bounds() == (-10, -10, 10, 10)


def test_line_collection_empty_bounds():
    lc = LineCollection()
    assert lc.bounds() is None


def test_line_collection_pen_up_length():
    lc = LineCollection([(0, 10), (10 + 10j, 500 + 500j, 10j), (0, -40)])
    assert lc.pen_up_length()[0] == 20.0


def test_line_collection_pen_up_trajectories():
    lc = LineCollection([(0, 100j, 1000, 10), (5j, 3, 25j), (3 + 3j, 100, 10j)])
    pen_up = lc.pen_up_trajectories()
    assert len(pen_up) == 2
    assert line_collection_contains(pen_up, [10, 5j])
    assert line_collection_contains(pen_up, [25j, 3 + 3j])


def test_line_collection_reverse():
    line_arr = [(0, 100j, 1000, 10), (5j, 3, 25j), (3 + 3j, 100, 10j)]
    lc = LineCollection(line_arr)
    lc.reverse()
    for i, line in enumerate(reversed(line_arr)):
        assert np.all(lc[i] == np.array(line))


def test_line_collection_flip_lines():
    line_arr = [(0, 100j, 1000, 10), (5j, 3, 25j), (3 + 3j, 100, 10j)]
    lc = LineCollection(line_arr)
    lc.flip_lines()
    for i, line in enumerate(line_arr):
        assert np.all(lc[i] == np.array(line[::-1]))


def test_line_collection_clone():
    metadata = {"line_width": 0.3}
    lc = LineCollection(([0, 1, 10 + 10j], [0, 10]), metadata=metadata)
    cloned = lc.clone()
    assert len(cloned) == 0
    assert cloned.metadata == metadata


def test_line_collection_clone_with_data():
    metadata = {"line_width": 0.3}
    lc = LineCollection(([0, 1, 10 + 10j], [0, 10]), metadata=metadata)
    cloned = lc.clone([(100, 100j + 200)])
    assert len(cloned) == 1
    assert np.all(cloned[0] == np.array((100, 100j + 200)))
    assert cloned.metadata == metadata


def test_line_collection_property():
    lc = LineCollection()

    lc.metadata["name"] = "Hello world"
    assert lc.property("name") == "Hello world"
    assert lc.property("missing") is None


def test_line_collection_set_property():
    lc = LineCollection()

    lc.set_property(vp.METADATA_FIELD_PEN_WIDTH, 0.1)
    assert lc.metadata[vp.METADATA_FIELD_PEN_WIDTH] == 0.1

    lc.set_property(vp.METADATA_FIELD_PEN_WIDTH, "0.2")
    assert lc.metadata[vp.METADATA_FIELD_PEN_WIDTH] == 0.2

    with pytest.raises(ValueError):
        lc.set_property(vp.METADATA_FIELD_PEN_WIDTH, "should fail")


def test_document_replace():
    doc = Document()
    doc.add([(0, 10 + 10j)], 1)
    doc.layers[1].set_property(vp.METADATA_FIELD_NAME, "test value")

    doc.replace([(10, 100j)], 1)

    assert np.all(doc.layers[1][0] == np.array([10, 100j]))
    assert doc.layers[1].metadata == {vp.METADATA_FIELD_NAME: "test value"}


def test_document_replace_bad_layer_id():
    doc = Document()
    with pytest.raises(ValueError):
        doc.replace([(0, 10j)], 1)


def test_document_swap_content():
    doc = Document()
    doc.add([(0, 1)], 1)
    doc.add([(0, 10)], 2)
    doc.layers[1].set_property(vp.METADATA_FIELD_NAME, "hello")
    doc.layers[2].set_property(vp.METADATA_FIELD_PEN_WIDTH, 0.15)

    doc.swap_content(1, 2)

    assert np.all(doc.layers[1][0] == np.array([0, 10]))
    assert np.all(doc.layers[2][0] == np.array([0, 1]))
    assert doc.layers[1].metadata == {vp.METADATA_FIELD_NAME: "hello"}
    assert doc.layers[2].metadata == {vp.METADATA_FIELD_PEN_WIDTH: 0.15}


def test_document_swap_content_bad_layer_id():
    doc = Document()

    with pytest.raises(ValueError):
        doc.swap_content(1, 2)

    doc.add([(0, 1)], 1)

    with pytest.raises(ValueError):
        doc.swap_content(1, 2)

    with pytest.raises(ValueError):
        doc.swap_content(2, 1)


def test_document_lid_iteration():
    lc = LineCollection([(0, 1 + 1j)])
    doc = Document()
    doc.add(lc, 1)

    for lc in doc.layers_from_ids([1, 2, 3, 4]):
        lc.append([3, 3 + 3j])

    assert doc.count() == 1
    assert len(doc.layers[1]) == 2


def test_document_bounds():
    doc = Document()
    doc.add(LineCollection([(-10, 10), (0, 0)]), 1)
    doc.add(LineCollection([(0, 0), (-10j, 10j)]), 2)
    assert doc.bounds() == (-10, -10, 10, 10)


def test_document_bounds_empty_layer():
    doc = Document()

    doc.add(LineCollection([(0, 10 + 10j)]), 1)
    doc.add(LineCollection())

    assert doc.bounds() == (0, 0, 10, 10)


def _all_line_collection_ops(lc: LineCollection):
    lc.merge(1)
    lc.scale(2, 2)
    lc.translate(2, 2)
    lc.rotate(10)
    lc.reloop(1)
    lc.skew(4, 4)
    lc.bounds()
    # to be continued...


def test_ops_on_empty_line_collection():
    lc = LineCollection()
    _all_line_collection_ops(lc)


def test_ops_on_degenerate_line_collection():
    lc = LineCollection([np.array([], dtype=complex).reshape(-1)])
    _all_line_collection_ops(lc)

    lc = LineCollection([np.array([complex(1, 1)])])
    _all_line_collection_ops(lc)


def _all_document_ops(doc: Document):
    doc.bounds()
    doc.length()
    doc.segment_count()
    # to be completed..


def test_ops_on_emtpy_document():
    doc = Document()
    _all_document_ops(doc)


def test_ops_on_document_with_emtpy_layer():
    doc = Document()
    lc = LineCollection()
    doc.add(lc, 1)
    _all_document_ops(doc)


@pytest.mark.parametrize(
    ["lines", "merge_lines"],
    [
        ([[0, 10], [30, 40]], [[0, 10], [30, 40]]),
        ([[0, 10], [10, 20], [30, 40]], [[0, 10, 10, 20], [30, 40]]),
        ([[10, 0], [20, 10], [40, 30]], [[0, 10, 10, 20], [30, 40]]),
    ],
)
def test_line_collection_merge(lines, merge_lines):
    lc = LineCollection(lines)
    lc.merge(0.1)

    assert _line_set_unoriented(lc) == _line_set_unoriented(merge_lines)


@pytest.mark.parametrize(
    ["lines", "merge_lines"],
    [
        (
            [(0, 100), (100, 200 + 100j)],
            [(0, 100, 100, 200 + 100j)],
        ),
        (
            [(100, 200 + 100j), (0, 100)],
            [(0, 100, 100, 200 + 100j)],
        ),
        (  # first line needs flipping to match
            [(100, 0), (100, 200 + 100j)],
            [(100, 0), (100, 200 + 100j)],
        ),
        (
            [(100, 200 + 100j), (100, 0)],
            [(100, 0), (100, 200 + 100j)],
        ),
    ],
)
def test_line_collection_merge_no_flip(lines, merge_lines):
    lc = LineCollection(lines)
    lc.merge(0.1, flip=False)

    assert _line_set_oriented(lc) == _line_set_oriented(merge_lines)


@pytest.mark.parametrize(
    ("lines", "flip", "expected"),
    [
        # A nearer turn competes with a straight continuation.
        ([[-1, 0], [0, 1j], [0.001, 1]], True, [[-1, 0, 0.001, 1], [0, 1j]]),
        # Endpoints with duplicate vertices still have a meaningful tangent.
        (
            [[-1, 0, 0], [0, 1j], [0.001, 0.001, 1]],
            True,
            [[-1, 0, 0, 0.001, 0.001, 1], [0, 1j]],
        ),
        # The straight continuation is the end of a reversed line.
        ([[1, 0], [0, 1j], [-1, -0.001]], True, [[1, 0, -0.001, -1], [0, 1j]]),
        # At the start of a line, prefer an aligned predecessor.
        ([[0, 1], [1j, 0], [-1, -0.001]], False, [[-1, -0.001, 0, 1], [1j, 0]]),
        # A candidate requiring flipping is unavailable with flip=False.
        ([[-1, 0], [0, 1j], [1, 0.001]], False, [[-1, 0, 0, 1j], [1, 0.001]]),
        # A collinear candidate beyond tolerance cannot be chosen.
        ([[-1, 0], [0, 1j], [0.02, 1]], True, [[-1, 0, 0, 1j], [0.02, 1]]),
        # A U-turn is not a straight continuation.
        ([[-1, 0], [0, -0.5], [0.001, 1]], True, [[-1, 0, 0.001, 1], [0, -0.5]]),
        # A zero-length line has no direction, so it is merged by proximity.
        ([[-1, 0], [0, 0], [0.001, 1j]], True, [[-1, 0, 0, 0, 0.001, 1j]]),
        ([[0, 0], [0.002, 1], [0.001, 1j]], False, [[0, 0, 0.001, 1j], [0.002, 1]]),
    ],
)
def test_line_collection_merge_prefers_straight_continuation(lines, flip, expected):
    lc = LineCollection(lines)
    lc.merge(0.01, flip=flip)

    assert _line_set_oriented(lc) == _line_set_oriented(expected)


def test_line_collection_merge_tolerance_is_exclusive():
    lc = LineCollection([[0, 10], [11, 20]])
    lc.merge(1)
    assert len(lc) == 2

    lc.merge(1.001)
    assert len(lc) == 1


@pytest.mark.parametrize(
    ("lines", "angle", "flip", "expected"),
    [
        # A sharp turn is closer, but is above the angular limit.
        (
            [[0, 10], [10, 10 + 10j], [10.1, 20 + 1j]],
            10,
            True,
            [[0, 10, 10.1, 20 + 1j], [10, 10 + 10j]],
        ),
        (
            [[0, 10], [10, 10 + 10j], [10.1, 20 + 1j]],
            5,
            True,
            [[0, 10], [10, 10 + 10j], [10.1, 20 + 1j]],
        ),
        # Both non-straight candidates satisfy the limit: choose the shallower turn.
        (
            [[0, 10], [10, 20 + 1.5j], [10.1, 20 + 1j]],
            10,
            True,
            [[0, 10, 10.1, 20 + 1j], [10, 20 + 1.5j]],
        ),
        # Near-straight turns tie for ranking, but the limit uses the actual angle.
        (
            [[0, 10], [10, 20 + 0.05j], [10.15, 20.15]],
            10,
            False,
            [[0, 10, 10, 20 + 0.05j], [10.15, 20.15]],
        ),
        (
            [[0, 10], [10, 20 + 0.05j], [10.15, 20.15]],
            0,
            False,
            [[0, 10, 10.15, 20.15], [10, 20 + 0.05j]],
        ),
        # The angular boundary is inclusive.
        ([[0, 10], [10, 10 + 10j]], 90, False, [[0, 10, 10, 10 + 10j]]),
        ([[0, 10], [10, 10 + 10j]], 89, False, [[0, 10], [10, 10 + 10j]]),
        ([[0, 10], [10.125, 20]], 0, False, [[0, 10, 10.125, 20]]),
        # Repeated endpoint vertices are ignored when computing tangents.
        ([[0, 10, 10], [10, 10, 20]], 0, False, [[0, 10, 10, 10, 10, 20]]),
        # Prepending and reversing each respect the angle limit and flip flag.
        ([[10, 20], [0, 10]], 0, False, [[0, 10, 10, 20]]),
        ([[0, 10], [20, 10]], 0, True, [[0, 10, 10, 20]]),
        ([[0, 10], [20, 10]], 0, False, [[0, 10], [20, 10]]),
        # A degenerate path has no turn angle and cannot satisfy an explicit limit.
        ([[0, 10], [10, 10]], 180, True, [[0, 10], [10, 10]]),
        # A U-turn is accepted at 180° only (without flipping).
        ([[0, 10], [10, 5]], 180, False, [[0, 10, 10, 5]]),
        ([[0, 10], [10, 5]], 179, False, [[0, 10], [10, 5]]),
    ],
)
def test_line_collection_merge_max_angle(lines, angle, flip, expected):
    lc = LineCollection(lines)
    lc.merge(0.2, flip=flip, max_angle=np.radians(angle))
    assert lc == LineCollection(expected)


def test_line_collection_merge_max_angle_preserves_exclusive_distance():
    lc = LineCollection([[0, 10], [10.125, 20]])
    lc.merge(0.125, max_angle=0)
    assert lc == LineCollection([[0, 10], [10.125, 20]])


def test_line_collection_merge_max_angle_prepend_rejects_turn():
    lc = LineCollection([[10, 20], [10j, 10]])
    lc.merge(0.2, flip=False, max_angle=np.radians(10))
    assert lc == LineCollection([[10, 20], [10j, 10]])


@pytest.mark.parametrize("angle", [-1, np.pi + 0.01, np.inf, np.nan])
def test_line_collection_merge_invalid_max_angle(angle):
    lc = LineCollection([[0, 10], [10, 20]])
    with pytest.raises(ValueError, match="max_angle"):
        lc.merge(0.2, max_angle=angle)
    assert lc == LineCollection([[0, 10], [10, 20]])


def test_line_collection_merge_straight_with_rounded_coordinates():
    """Rounding makes collinear segments slightly non-parallel, they must still be matched."""

    def pt(x, y):
        p = complex(x, y) * np.exp(1j * np.radians(17))
        return complex(round(p.real, 3), round(p.imag, 3))

    # A 3x3 "#" pattern: at each crossing, going straight competes with turning.
    rows = [[pt(x, y) for x in (0, 10, 20, 30)] for y in (10, 20)]
    columns = [[pt(x, y) for y in (0, 10, 20, 30)] for x in (10, 20)]
    # The last segments come first, so that ties are not resolved in favor of going straight.
    segments = [line[i : i + 2] for i in (2, 1, 0) for line in columns + rows]

    lc = LineCollection(segments)
    lc.merge(0.01)

    assert len(lc) == 4
    for line in lc:
        directions = np.diff(line)[np.abs(np.diff(line)) > 0.01]
        assert len(directions) == 3
        assert np.allclose(np.angle(directions / directions[0]), 0, atol=np.radians(1))


@pytest.mark.parametrize("flip", [True, False])
def test_line_collection_merge_many_lines_at_same_point(monkeypatch, flip):
    """Crowded points use a vectorized search, which must give the same result as the loop."""
    rng = np.random.default_rng(0)
    # Rays 1.2° apart, half of them pointing inward, so each has one straight continuation.
    rays = [100 * np.exp(1j * np.radians(1.2 * i)) for i in range(300)]
    lines = [[0, p] if i >= 150 else [p, 0] for i, p in enumerate(rays)]
    # Gaps of various lengths, ties, repeated points, dots, and single points.
    gaps = rng.integers(-2, 3, (60, 2)) @ [0.05, 0.05j]
    lines += [[gap, gap, gap + 10j] for gap in gaps]
    lines += [[0, 0], [0.05, 0.05], [0]] * 5
    lines = [lines[i] for i in rng.permutation(len(lines))]

    vectorized = LineCollection(lines)
    vectorized.merge(0.1, flip=flip)
    monkeypatch.setattr("vpype.line_index._VECTORIZE_THRESHOLD", len(lines))
    looped = LineCollection(lines)
    looped.merge(0.1, flip=flip)

    assert len(vectorized) < len(lines)
    assert len(vectorized) == len(looped)
    for line, expected in zip(vectorized, looped):
        np.testing.assert_array_equal(line, expected)


@pytest.mark.parametrize(("angles", "limit"), [([5], 10), ([30, -30], 30)])
def test_line_collection_merge_crowded_max_angle(monkeypatch, angles, limit):
    # The closest lines turn too sharply. Equal turns must keep input order.
    candidates = [[0.1, 0.1 + 10 * np.exp(1j * np.radians(a))] for a in angles]
    lines = [[-10, 0]] + [[0, 10j]] * 60 + candidates
    vectorized = LineCollection(lines)
    vectorized.merge(0.2, flip=False, max_angle=np.radians(limit))
    monkeypatch.setattr("vpype.line_index._VECTORIZE_THRESHOLD", len(lines))
    looped = LineCollection(lines)
    looped.merge(0.2, flip=False, max_angle=np.radians(limit))

    assert len(vectorized) == len(looped) == len(lines) - 1
    np.testing.assert_array_equal(vectorized[0], [-10, 0, *candidates[0]])
    for line, expected in zip(vectorized, looped):
        np.testing.assert_array_equal(line, expected)


def test_line_collection_merge_many_lines_at_same_point_prefers_straight():
    # The ray opposite to the first one is the last candidate.
    rays = [[0, 10 * np.exp(1j * np.radians(angle))] for angle in range(0, 182, 2)]
    lc = LineCollection(rays)
    lc.merge(0.1)
    np.testing.assert_array_equal(lc[0], [rays[-1][1], 0, 0, rays[0][1]])


def test_line_collection_merge_many_lines_at_same_point_exact_tie():
    """Distances must be rounded in the same way with and without vectorization."""
    z = np.complex128(-0.12224312049589536 - 0.07694926076009523j)
    lines = [[-1, 0], [z, z + 1], [abs(z), abs(z) + 1]] + [[0.14j, 1.14j]] * 60
    lc = LineCollection(lines)
    lc.merge(0.2, flip=False)
    # Both are equally close, so the first one is used.
    np.testing.assert_array_equal(lc[0][:4], [-1, 0, z, z + 1])


def test_document_clone():
    doc = Document()
    doc.add(LineCollection([(0, 1)]), 1)
    doc.page_size = 3, 4

    new_doc = doc.clone()
    assert len(new_doc.layers) == 0
    assert new_doc.page_size == (3, 4)


def test_document_exists_none():
    doc = Document()
    doc.add(LineCollection([[0, 1 + 1j], [2 + 2j, 3 + 3j, 4 + 4j]]), 1)

    assert doc.exists(1)
    assert not doc.exists(2)
    assert not doc.exists(None)


def test_document_add_to_sources(tmp_path):
    path = tmp_path / "some_file.txt"
    path.touch()

    doc = Document()
    doc.add(LineCollection([[0, 1 + 1j], [2 + 2j, 3 + 3j, 4 + 4j]]), 1)

    doc.add_to_sources(path)
    assert path in doc.property(vp.METADATA_FIELD_SOURCE_LIST)
    assert path == doc.property(vp.METADATA_FIELD_SOURCE)

    path2 = tmp_path / "doest_exist.txt"
    doc.add_to_sources(path2)
    assert path2 not in doc.property(vp.METADATA_FIELD_SOURCE_LIST)
    assert path2 != doc.property(vp.METADATA_FIELD_SOURCE)

    with pytest.raises(Exception):
        doc.add_to_sources(sys.stdin)


def test_line_collection_equality(make_line_collection):
    lc = make_line_collection()
    assert lc == lc
    assert lc == copy.deepcopy(lc)

    lc_clone = lc.clone()
    lc_clone.extend(lc)
    assert lc == lc_clone

    lc_no_metadata = copy.deepcopy(lc)
    lc_no_metadata.metadata = {}
    assert lc != lc_no_metadata

    lc_new_metadata = copy.deepcopy(lc)
    lc_new_metadata.set_property("test_line_collection_equality_prop", "hello")
    assert lc != lc_new_metadata

    lc_miss_one_line = lc.clone()
    lc_miss_one_line.extend(lc[:-1])
    assert lc != lc_miss_one_line

    lc_one_more_line = copy.deepcopy(lc)
    lc_one_more_line.append(np.array([0, 100, 100j]))
    assert lc != lc_one_more_line

    assert lc != "wrong type"


def test_document_equality(make_document, make_line_collection):
    doc = make_document()

    assert doc == doc
    assert doc == copy.deepcopy(doc)

    doc_clone = doc.clone()
    for lid, layer in doc.layers.items():
        doc_clone.add(copy.deepcopy(layer), lid, with_metadata=True)
    assert doc == doc_clone

    doc_no_metadata = copy.deepcopy(doc)
    doc.metadata = {}
    assert doc != doc_no_metadata

    doc_new_metadata = copy.deepcopy(doc)
    doc_new_metadata.set_property("test_document_equality_prop", "hello")
    assert doc != doc_new_metadata

    doc_miss_one_layer = copy.deepcopy(doc)
    del doc_miss_one_layer.layers[1]
    assert doc != doc_miss_one_layer

    doc_one_more_layer = copy.deepcopy(doc)
    doc_one_more_layer.add(make_line_collection())
    assert doc != doc_one_more_layer

    doc_one_more_line = copy.deepcopy(doc)
    doc_one_more_line.layers[1].append(np.array([0, 100, 100j]))
    assert doc != doc_one_more_line

    assert doc != "wrong type"


@pytest.mark.parametrize(
    ["lines", "expected"],
    [
        # inside: crossing, overlapping and self-crossing lines are unchanged
        ([[-1, 1], [-1j, 1j]], [[-1, 1], [-1j, 1j]]),
        ([[-1, 1], [-1, 1]], [[-1, 1], [-1, 1]]),
        ([[-1, 1, -1]], [[-1, 1, -1]]),
        ([[-2, 2, 2 + 2j, 2j, -2j]], [[-2, 2, 2 + 2j, 2j, -2j]]),
        # crossing the circle
        ([[-20, 20], [20j, -20j]], [[-10, 10], [10j, -10j]]),
        ([[-20, 0, 5j, -5j, 0, 20]], [[-10, 0, 5j, -5j, 0, 10]]),
        ([[0, 20, 20 + 20j, 20j, 0]], [[0, 10], [10j, 0]]),
        # outside
        ([[20, 20 + 20j], [-20 + 15j, 20 + 15j]], []),
        # outside, touching the circle
        ([[10, 20]], []),
    ],
)
def test_line_collection_circle_crop(lines, expected):
    lc = LineCollection(lines)
    lc.circle_crop(0, 0, 10)
    assert len(lc) == len(expected)
    for line, expected_line in zip(lc, expected):
        assert len(line) == len(expected_line)
        assert np.allclose(line, expected_line, atol=1e-3)


def test_line_collection_circle_crop_twice():
    angles = np.linspace(0, 3, 100)
    lc = LineCollection([[20 * np.exp(1j * a), 1 - 20 * np.exp(1j * a)] for a in angles])
    lc.circle_crop(0, 0, 10)
    length = lc.length()
    lc.circle_crop(0, 0, 10)
    assert len(lc) == 100
    assert np.isclose(lc.length(), length)
