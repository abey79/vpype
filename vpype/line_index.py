from __future__ import annotations

import cmath
import logging
import math
from collections.abc import Iterable

import numpy as np
from scipy.spatial import KDTree

# REMINDER: anything added here must be added to docs/api.rst
__all__ = ["LineIndex"]

# Lines within 1° of each other count as a straight continuation. This only affects which line
# is merged next, not the geometry, and absorbs the rounding of SVG coordinates.
_STRAIGHT_ANGLE = math.radians(1)

# Above this number of candidates, comparing them with NumPy is faster than one by one.
_VECTORIZE_THRESHOLD = 50


class LineIndex:
    """Wrapper to scipy.spatial.KDTree to facilitate systematic processing of a line
    collection.

    Implementation note: we use the `available` bool array because deleting stuff from the
    index is costly.
    """

    def __init__(self, lines: Iterable[np.ndarray], reverse: bool = False):
        self.lines = [line for line in lines if len(line) > 0]
        self.reverse = reverse
        # endpoints and directions by orientation, see `_endpoint_arrays()`
        self._endpoint_cache: dict[bool, tuple[np.ndarray, np.ndarray]] = {}
        self._make_index()

    def _make_index(self) -> None:
        logging.info(f"LineIndex: creating index for {len(self.lines)} lines")
        self.available = np.ones(shape=len(self.lines), dtype=bool)

        # create rtree index
        self.index = KDTree(
            np.array([(line[0].real, line[0].imag) for line in self.lines]).reshape(-1, 2)
        )

        # create reverse index
        if self.reverse:
            self.rindex = KDTree(
                np.array([(line[-1].real, line[-1].imag) for line in self.lines]).reshape(
                    -1, 2
                )
            )

    def _reindex(self) -> None:
        self.lines = [line for idx, line in enumerate(self.lines) if self.available[idx]]
        self._endpoint_cache = {
            reverse: (endpoints[self.available], directions[self.available])
            for reverse, (endpoints, directions) in self._endpoint_cache.items()
        }
        self._make_index()

    def __len__(self) -> int:
        return int(np.count_nonzero(self.available))

    def __getitem__(self, item):
        return self.lines[item]

    def pop_front(self) -> np.ndarray:
        if len(self) == 0:
            raise RuntimeError
        idx = int(np.argmax(self.available))
        self.available[idx] = False
        return self.lines[idx]

    def pop(self, idx: int) -> np.ndarray | None:
        if not self.available[idx]:
            return None
        self.available[idx] = False
        return self.lines[idx]

    def _find_best_join(
        self,
        line: np.ndarray,
        max_dist: float,
        *,
        prepend: bool,
        flip: bool,
        max_angle: float | None = None,
    ) -> tuple[int | None, bool]:
        """Find the best continuation within the distance and optional turn-angle limits.

        The index must have been created with `reverse=True`.
        """
        p = line[0] if prepend else line[-1]
        inward = self._endpoint_direction(line, reverse=not prepend)
        direction = -inward if inward is not None else None
        best: tuple[float, float, bool, int] | None = None

        for index, reverse in ((self.index, False), (self.rindex, True)):
            if not flip and reverse != prepend:
                continue
            candidates = index.query_ball_point((p.real, p.imag), max_dist)
            if len(candidates) > _VECTORIZE_THRESHOLD:
                # Used lines are still in the index, so drop them once they are the majority.
                if 2 * len(self) < len(self.lines):
                    self._reindex()
                    return self._find_best_join(
                        line, max_dist, prepend=prepend, flip=flip, max_angle=max_angle
                    )
                # Many lines share this point: only keep the best one for the loop below.
                candidates = self._best_candidate(
                    np.array(candidates),
                    p,
                    direction,
                    max_dist,
                    reverse=reverse,
                    max_angle=max_angle,
                )
            for idx in candidates:
                if not self.available[idx]:
                    continue
                other = self.lines[idx]
                distance = abs((other[-1] if reverse else other[0]) - p)
                # `query_ball_point()` includes the upper bound, but `max_dist` is exclusive.
                if distance >= max_dist:
                    continue
                other_direction = self._endpoint_direction(other, reverse=reverse)
                if max_angle is not None:
                    if direction is None or other_direction is None:
                        continue
                    angle = np.abs(np.angle(np.divide(other_direction, direction)))
                    if not (angle <= max_angle or abs(angle - max_angle) <= 1e-12):
                        continue
                    # Round only for ranking, so symmetric turns tie despite floating error.
                    priority = 0.0 if angle <= _STRAIGHT_ANGLE else float(np.round(angle, 12))
                else:
                    straight = (
                        direction is not None
                        and other_direction is not None
                        and abs(cmath.phase(other_direction / direction)) <= _STRAIGHT_ANGLE
                    )
                    priority = float(not straight)

                # If both orientations are tied, prefer forward, then the original index.
                key = (priority, distance, reverse, idx)
                if best is None or key < best:
                    best = key

        if best is None:
            return None, False
        return best[3], best[2]

    def _best_candidate(
        self,
        idxs: np.ndarray,
        p: complex,
        direction: complex | None,
        max_dist: float,
        *,
        reverse: bool,
        max_angle: float | None,
    ) -> list[int]:
        """Vectorized equivalent of the ranking in `_find_best_join()`, for one orientation.

        Returns a list with the best line, or an empty list if none is suitable.
        """
        idxs = idxs[self.available[idxs]]
        endpoints, directions = self._endpoint_arrays(reverse=reverse)
        # `np.hypot()` rounds like `abs()` on a scalar, unlike `np.abs()`, so ties are kept.
        deltas = endpoints[idxs] - p
        distances = np.hypot(deltas.real, deltas.imag)
        within = distances < max_dist
        idxs, distances = idxs[within], distances[within]
        if len(idxs) == 0:
            return []

        if max_angle is not None:
            if direction is None:
                return []
            angles = np.abs(np.angle(directions[idxs] / direction))
            allowed = (angles <= max_angle) | (np.abs(angles - max_angle) <= 1e-12)
            if not allowed.any():
                return []
            idxs, distances, angles = idxs[allowed], distances[allowed], angles[allowed]
            priorities = np.where(angles <= _STRAIGHT_ANGLE, 0.0, np.round(angles, 12))
            best = priorities == priorities.min()
            idxs, distances = idxs[best], distances[best]
        elif direction is not None:
            # Undefined directions are NaN, which never compares as straight.
            straight = np.abs(np.angle(directions[idxs] / direction)) <= _STRAIGHT_ANGLE
            if straight.any():
                idxs, distances = idxs[straight], distances[straight]
        return [int(idxs[distances == distances.min()].min())]

    def _endpoint_arrays(self, *, reverse: bool) -> tuple[np.ndarray, np.ndarray]:
        """Get the start or end of all lines, and their directions (NaN if undefined)."""
        if reverse not in self._endpoint_cache:
            directions = [
                self._endpoint_direction(line, reverse=reverse) for line in self.lines
            ]
            self._endpoint_cache[reverse] = (
                np.array([line[-1 if reverse else 0] for line in self.lines]),
                np.array([np.nan if d is None else d for d in directions], dtype=complex),
            )
        return self._endpoint_cache[reverse]

    @staticmethod
    def _endpoint_direction(line: np.ndarray, *, reverse: bool) -> complex | None:
        """Get the unit vector pointing into a line from its start or end."""
        endpoint = line[-1] if reverse else line[0]
        for point in line[-2::-1] if reverse else line[1:]:
            delta = point - endpoint
            if delta != 0:
                return complex(delta / abs(delta))
        return None

    # noinspection PyUnboundLocalVariable
    def find_nearest(self, p: complex) -> tuple[int, bool]:
        while True:
            idx, dist = self._find_nearest_in_index(p, self.index)
            if self.reverse:
                ridx, rdist = self._find_nearest_in_index(p, self.rindex)

                if ridx is not None and idx is not None:
                    break
            elif idx is not None:
                break
            self._reindex()

        if self.reverse:
            if rdist < dist:
                return ridx, True  # type: ignore
            else:
                return idx, False
        else:
            return idx, False

    def _find_nearest_in_index(self, p: complex, index: KDTree) -> tuple[int | None, float]:
        """Check the N nearest lines, hopefully find one that is active."""

        dists, idxs = index.query((p.real, p.imag), k=100)
        for dist, idx in zip(dists, idxs):
            if ~np.isinf(dist) and self.available[idx]:
                return idx, dist

        return None, 0.0
