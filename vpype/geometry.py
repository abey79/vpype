from __future__ import annotations

import math
from typing import Literal

import numpy as np
import shapely
from shapely import Polygon

__all__ = [
    "line_length",
    "is_closed",
    "interpolate",
    "crop_half_plane",
    "crop",
    "reloop",
    "round_corners",
]

# Rounding a very sharp corner removes a long tip. The radius is reduced such that the path
# moves by at most about this many times the requested radius, which is enough for the full
# radius with inside angles down to 30°.
_MAX_TIP_REMOVAL = 3


def line_length(line: np.ndarray) -> float:
    """Compute the length of a line."""
    return float(np.sum(np.abs(np.diff(line))))


def is_closed(line: np.ndarray, tolerance: float) -> bool:
    """Check if a line is closed.

    Args:
        line: the line to test
        tolerance: max distance between starting and ending point to consider a path is_closed

    Returns:
        True if line is is_closed
    """
    return len(line) > 1 and np.abs(line[-1] - line[0]) <= tolerance


def interpolate(line: np.ndarray, step: float) -> np.ndarray:
    """Divide the segments of `line` so that none is longer than `step`.

    Each segment longer than `step` is divided into equal parts. The existing points are kept,
    so the shape of the line does not change.

    Args:
        line: 1D array of complex
        step: maximum length of the resulting segments

    Returns:
        interpolated 1D array of complex
    """

    counts = np.maximum(1, np.ceil(np.abs(np.diff(line)) / step)).astype(int)
    indices = np.hstack([0, np.cumsum(counts)])
    return np.interp(np.arange(indices[-1] + 1), indices, line)


def _interpolate_crop(start: complex, stop: complex, loc: float, axis: int) -> complex:
    """Interpolate between two points at a given coordinates."""

    start_dim, stop_dim = (start.real, stop.real) if axis == 0 else (start.imag, stop.imag)

    diff = stop_dim - start_dim
    if diff == 0:
        raise ValueError("cannot interpolate line parallel to axis")

    r = (loc - start_dim) / diff

    if r < 0.5:
        return start + (stop - start) * r
    else:
        return stop - (stop - start) * (1.0 - r)


def crop_half_plane(
    line: np.ndarray, loc: float, axis: int, keep_smaller: bool
) -> list[np.ndarray]:
    """Crop a path at a axis-aligned location.

    The path is cut at location x=loc for axis=0, and y=loc for axis=1. The argument
    `keep_smaller` controls which part of the path is discarded.

    Args:
        line: path to crop
        loc: coordinate at which the cut is made
        axis: 0 for a cut along x axis, 1 for y axis
        keep_smaller: if True, parts of `line` with coordinates smaller or equal than `loc`
            are kept, and the reverse otherwise

    Returns:
        list of paths
    """

    if axis not in [0, 1]:
        raise ValueError("axis must be either 0 or 1")

    line_test_dim = line.real if axis == 0 else line.imag
    if keep_smaller:
        outside = line_test_dim > loc
    else:
        outside = line_test_dim < loc

    if np.all(outside):
        return []
    elif np.all(~outside):
        return [line]

    diff = np.diff(outside.astype(int))
    (start_idx,) = np.nonzero(diff == -1)
    (stop_idx,) = np.nonzero(diff == 1)

    # The following properties are expected after normalization:
    #   - len(start_idx) == len(stop_idx)
    #   - (start_idx, stop_idx) are streak of points that must be kept
    #   - start_idx == -1 means beginning of line in not to be cropped
    #   - stop_idx == inf means end of line is not to be cropped
    inf = len(line)
    if len(start_idx) == 0:
        start_idx = np.array([-1])
    if len(stop_idx) == 0:
        stop_idx = np.array([inf])
    if start_idx[0] > stop_idx[0]:
        start_idx = np.hstack([-1, start_idx])
    if stop_idx[-1] < start_idx[-1]:
        stop_idx = np.hstack([stop_idx, inf])

    line_arr = []
    for start, stop in zip(start_idx, stop_idx):
        if start == -1:
            sub_line = np.hstack(
                [line[: stop + 1], _interpolate_crop(line[stop], line[stop + 1], loc, axis)]
            )
        elif stop == inf:
            sub_line = np.hstack(
                [
                    _interpolate_crop(line[start], line[start + 1], loc, axis),
                    line[start + 1 :],
                ]
            )
        else:
            sub_line = np.hstack(
                [
                    _interpolate_crop(line[start], line[start + 1], loc, axis),
                    line[start + 1 : stop + 1],
                    _interpolate_crop(line[stop], line[stop + 1], loc, axis),
                ]
            )

        # check cases where coordinate lie on threshold
        sub_start = 1 if sub_line[0] == sub_line[1] else 0
        sub_stop = (len(sub_line) - 1) if sub_line[-1] == sub_line[-2] else len(sub_line)
        if sub_stop >= sub_start + 2:
            line_arr.append(sub_line[sub_start:sub_stop])

    return line_arr


def _crop_half_plane_mult(lines: list[np.ndarray], loc: float, axis: int, keep_smaller: bool):
    new_lines = []
    for line in lines:
        new_lines.extend(crop_half_plane(line, loc=loc, axis=axis, keep_smaller=keep_smaller))
    return new_lines


def crop(line: np.ndarray, x1: float, y1: float, x2: float, y2: float) -> list[np.ndarray]:
    """Crop a polyline to a rectangular area.

    Args:
        line: line to crop
        x1: left coordinate of the crop area
        y1: bottom coordinate of the crop area
        x2: right coordinate of the crop area
        y2: top coordinate of the crop area

    Returns:
        list of lines resulting of the crop (emtpy if x1 > x2 or y1 > y2)
    """
    line_list = _crop_half_plane_mult([line], x1, axis=0, keep_smaller=False)
    line_list = _crop_half_plane_mult(line_list, x2, axis=0, keep_smaller=True)
    line_list = _crop_half_plane_mult(line_list, y1, axis=1, keep_smaller=False)
    return _crop_half_plane_mult(line_list, y2, axis=1, keep_smaller=True)


def _crop_convex(line: np.ndarray, area: Polygon) -> list[np.ndarray]:
    """Crop a line to a convex area.

    Segments are processed one by one, because Shapely's intersection of a whole geometry also
    splits lines where they cross and removes overlapping segments.
    """
    segments = shapely.linestrings(
        np.column_stack([line[:-1], line[1:]]).view(dtype=float).reshape(-1, 2, 2)
    )
    covered = shapely.covers(area, segments)
    if covered.all():
        return [line]

    segments[~covered] = shapely.intersection(segments[~covered], area)

    result: list[list[complex]] = []
    for i in np.flatnonzero(~shapely.is_empty(segments)):
        start, stop = line[i], line[i + 1]
        if not covered[i]:
            points = shapely.get_coordinates(segments[i]).view(dtype=complex).reshape(-1)
            # keep the points closest to each end: the intersection may have several parts
            start = points[np.argmin(np.abs(points - start))]
            stop = points[np.argmin(np.abs(points - stop))]
            if start == stop:
                continue  # the segment only touches the area

        if result and result[-1][-1] == start == line[i]:
            result[-1].append(stop)
        else:
            result.append([start, stop])

    return [np.array(points) for points in result]


def reloop(line: np.ndarray, loc: int | None = None) -> np.ndarray:
    """Change the seam of a closed path. Closed-ness is not checked. Beginning and end points
    are averaged to compute a new point. A new seam location can be provided or will be chosen
    randomly.

    Args:
        line: path to reloop
        loc: new seam location

    Returns:
        re-seamed path
    """

    if loc is None:
        loc = np.random.randint(len(line) - 1)
    end_point = 0.5 * (line[0] + line[-1])
    line[0] = end_point
    line[-1] = end_point
    return np.hstack([line[loc:], line[1 : min(loc + 1, len(line))]])


def _turn_angles(points: np.ndarray, closed: bool) -> np.ndarray:
    """Compute the signed change of direction at each point, in radians.

    It is 0 at both ends of open paths. The last point of closed paths must not repeat the
    first one.
    """
    if closed:
        directions = np.roll(points, -1) - points
        return np.angle(directions / np.roll(directions, 1))
    directions = np.diff(points)
    return np.hstack([0, np.angle(directions[1:] / directions[:-1]), 0])


def _remove_duplicates(points: np.ndarray, closed: bool) -> np.ndarray:
    """Remove points identical to the previous one, whose direction is undefined."""
    keep = points != np.roll(points, 1)
    if not closed:
        keep[0] = True
    return points[keep]


def _remove_small_steps(
    points: np.ndarray, closed: bool, min_turn: float, tolerance: float
) -> np.ndarray:
    """Remove segments shorter than `tolerance` between two corners.

    They would prevent both corners from being rounded, and are typically found where lines
    have been merged.
    """
    while len(points) > 3:
        corners = np.abs(_turn_angles(points, closed)) > min_turn
        short = np.abs(np.roll(points, -1) - points) < tolerance
        short &= corners & np.roll(corners, -1)
        if not closed:
            short[-1] = False
        # consecutive short segments are removed one at a time, as they may add up
        idx = np.flatnonzero(short & ~np.roll(short, 1))
        if len(idx) == 0:
            break
        # remove the segment's end point, unless it is the end of the path
        drop = (idx + 1) % len(points)
        if not closed:
            drop[drop == len(points) - 1] -= 1
        # removing the tip of a small spike leaves two identical points
        points = _remove_duplicates(np.delete(points, drop), closed)
    return points


def round_corners(
    line: np.ndarray, radius: float, *, angle: float, quantization: float, tolerance: float
) -> np.ndarray:
    """Replace the corners of a path by arcs.

    The radius is reduced when a corner is too close to another corner or to the end of the
    path, and for corners with an inside angle of less than 30°. Next to curves, the arc is
    approximate and blends with the curve.

    The seam of closed paths may be moved, and segments shorter than `tolerance` between two
    corners are removed.

    Args:
        line: the line to process
        radius: desired radius
        angle: minimum change of direction for a point to be considered a corner, in degrees
            (0 is straight ahead, 180 is a U-turn)
        quantization: maximum length of the segments approximating the arcs
        tolerance: corners are left untouched if rounding them would move the path by less
            than this distance, or if their radius would be smaller than this distance; also
            the maximum gap between both ends of a path for it to be considered closed

    Returns:
        the line with rounded corners
    """
    if len(line) < 3:
        return line

    closed = len(line) > 3 and is_closed(line, tolerance)
    points = _remove_duplicates(line[:-1] if closed else line, closed)
    if len(points) < 3:
        return line

    min_turn = math.radians(angle)
    points = _remove_small_steps(points, closed, min_turn, tolerance)
    if len(points) < 3:
        return line

    turns = np.abs(_turn_angles(points, closed))
    corners = np.flatnonzero(turns > min_turn)
    if len(corners) == 0:
        return line
    turns = turns[corners]
    if closed:
        # start from a corner, so that all the others are away from the seam
        points = np.roll(points, -corners[0])
        points = np.append(points, points[0])
        corners -= corners[0]

    # Positions are expressed as distances along the path. Each corner may use half of the
    # path up to the next corner, or all of it up to the end of the path.
    distances = np.hstack([0, np.cumsum(np.abs(np.diff(points)))])
    length = distances[-1]
    pos = distances[corners]
    if closed:
        gaps = np.diff(np.hstack([pos, length])) / 2
        available = np.minimum(gaps, np.roll(gaps, 1))
    else:
        gaps = np.hstack([pos[0], np.diff(pos) / 2, length - pos[-1]])
        available = np.minimum(gaps[1:], gaps[:-1])

    # An arc of radius r removes `r * tan(turn / 2)` on each side of the corner, and moves the
    # path by `cut * tan(turn / 4)`.
    cuts = np.minimum(radius * np.tan(turns / 2), available)
    cuts = np.minimum(cuts, _MAX_TIP_REMOVAL * radius / np.tan(turns / 4))
    radii = cuts / np.tan(turns / 2)
    rounded = (cuts * np.tan(turns / 4) >= tolerance) & (radii >= tolerance)
    rounded &= turns < math.pi - 1e-6  # U-turns cannot be rounded, even with no tolerance
    if not np.any(rounded):
        return line

    def _point(d: float) -> complex:
        return complex(np.interp(d, distances, points))

    def _direction(d: float, side: Literal["left", "right"]) -> complex:
        i = int(np.clip(np.searchsorted(distances, d, side) - 1, 0, len(points) - 2))
        delta = points[i + 1] - points[i]
        return complex(delta / abs(delta))

    def _section(start: float, stop: float) -> np.ndarray:
        i, j = np.searchsorted(distances, start, "right"), np.searchsorted(distances, stop)
        return np.hstack([_point(start), points[i:j], _point(stop)])

    arcs = [
        (p - cut, p + cut, 4 / 3 * math.tan(turn / 4) * r)
        for p, cut, turn, r in zip(
            pos[rounded], cuts[rounded], turns[rounded], radii[rounded], strict=True
        )
    ]
    current = 0.0
    if arcs[0][0] < 0:  # corner on the seam of a closed path
        start, current, handle = arcs.pop(0)
        arcs.append((length + start, current, handle))

    sections = []
    for start, stop, handle in arcs:
        # cubic Bézier curve which approximates an arc if both sides are straight
        p0, p3 = _point(start), _point(stop)
        p1 = p0 + handle * _direction(start, "left")
        p2 = p3 - handle * _direction(stop, "right")
        max_speed = 3 * max(abs(p1 - p0), abs(p2 - p1), abs(p3 - p2))
        n = max(2, math.ceil(max_speed / quantization))
        t = np.linspace(0, 1, n + 1)
        sections.append(_section(current, start))
        sections.append(
            (1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t**2 * p2 + t**3 * p3
        )
        current = stop
    if arcs[-1][1] > arcs[-1][0]:  # the last arc does not cross the seam
        sections.append(_section(current, length))

    result = np.hstack(sections)
    result = result[np.hstack([True, np.abs(np.diff(result)) > 1e-9])]
    result[-1] = result[0] if closed else line[-1]
    return result
