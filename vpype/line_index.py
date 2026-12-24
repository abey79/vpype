from __future__ import annotations

import logging
from collections.abc import Iterable

import numpy as np
from scipy.spatial import KDTree

# REMINDER: anything added here must be added to docs/api.rst
__all__ = ["LineIndex"]


class LineIndex:
    """Wrapper to scipy.spatial.KDTree to facilitate systematic processing of a line
    collection.

    Implementation note: we use the `available` bool array because deleting stuff from the
    index is costly.
    """

    def __init__(self, lines: Iterable[np.ndarray], reverse: bool = False):
        self.lines = [line for line in lines if len(line) > 0]
        self.reverse = reverse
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
        self, line: np.ndarray, max_dist: float, *, prepend: bool, flip: bool
    ) -> tuple[int | None, bool]:
        """Prefer a straight continuation over a closer turn within the distance limit."""
        p = line[0] if prepend else line[-1]
        inward = self._endpoint_direction(line, reverse=not prepend)
        direction = -inward if inward is not None else None
        best: tuple[bool, float, bool, int] | None = None

        indexes = [(self.index, False)]
        if self.reverse:
            indexes.append((self.rindex, True))

        for index, reverse in indexes:
            if not flip and reverse != prepend:
                continue
            for idx in index.query_ball_point((p.real, p.imag), max_dist):
                if not self.available[idx]:
                    continue
                other = self.lines[idx]
                distance = abs((other[-1] if reverse else other[0]) - p)
                # KDTree.query(), used by find_nearest_within(), excludes the upper bound.
                if distance >= max_dist:
                    continue
                other_direction = self._endpoint_direction(other, reverse=reverse)
                straight = (
                    direction is not None
                    and other_direction is not None
                    and abs(direction - other_direction) <= 1e-9
                )
                # Prioritize co-linear, same-direction tangents; otherwise retain proximity.
                # If both orientations are tied, prefer forward, then the original index.
                key = (not straight, distance, reverse, idx)
                if best is None or key < best:
                    best = key

        if best is None:
            return None, False
        return best[3], best[2]

    @staticmethod
    def _endpoint_direction(line: np.ndarray, *, reverse: bool) -> complex | None:
        """Get the unit vector pointing into a line from its start or end."""
        endpoint = line[-1] if reverse else line[0]
        for point in line[-2::-1] if reverse else line[1:]:
            delta = point - endpoint
            if delta != 0:
                return complex(delta / abs(delta))
        return None

    def find_nearest_within(self, p: complex, max_dist: float) -> tuple[int | None, bool]:
        """Find the closest line, assuming a maximum admissible distance.
        Returns a tuple of (idx, reverse), where `idx` may be None if nothing is found.
        `reverse` indicates whether or not a line ending has been matched instead of a start.
        False is always returned if index was created with `reverse=False`.
        """

        ridx = None
        rdist: float | None = 0.0

        while True:
            reindex, idx, dist = self._find_nearest_within_in_index(p, max_dist, self.index)
            if reindex:
                self._reindex()
                continue

            if self.reverse:
                reindex, ridx, rdist = self._find_nearest_within_in_index(
                    p, max_dist, self.rindex
                )
                if reindex:
                    self._reindex()
                    continue
            break

        if self.reverse:
            if idx is None and ridx is None:
                return None, False
            elif idx is not None and ridx is None:
                return idx, False
            elif idx is None and ridx is not None:
                return ridx, True
            elif rdist < dist:  # type: ignore
                return ridx, True
            else:
                return idx, False
        else:
            return idx, False

    def _find_nearest_within_in_index(
        self, p: complex, max_dist: float, index: KDTree
    ) -> tuple[bool, int | None, float | None]:
        """Find nearest in specific index. Return (reindex, idx, dist) tuple, where
        reindex indicates if a reindex is needed.
        """

        # For performance reason, we query only a max of k candidates. In the special case
        # where all distances are not inf and none are available, we might have more than k
        # suitable candidate, so we reindex and loop. Otherwise, we check the query results
        # for availability and not inf and return anything found
        dists, idxs = index.query((p.real, p.imag), k=50, distance_upper_bound=max_dist)
        dists = np.array(dists)

        not_inf = ~np.isinf(dists)
        if np.all(not_inf) and np.all(~self.available[idxs[not_inf]]):
            return True, None, 0

        candidates = self.available[idxs[not_inf]]

        if np.any(candidates):
            idx = np.argmax(candidates)
            return False, idxs[not_inf][idx], dists[not_inf][idx]
        else:
            return False, None, 0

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
