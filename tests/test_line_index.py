from __future__ import annotations

import numpy as np
import pytest

from vpype import LineCollection, LineIndex

from .conftest import random_line


def test_pop_front():
    lines = [random_line(5), random_line(3), random_line(7)]
    lc = LineCollection(lines)
    idx = LineIndex(lc)

    assert np.all(idx.pop_front() == lines[0])
    assert np.all(idx.pop_front() == lines[1])
    assert np.all(idx.pop_front() == lines[2])
    assert len(idx) == 0


def test_pop():
    lines = [random_line(5), random_line(3), random_line(7)]
    lc = LineCollection(lines)
    idx = LineIndex(lc)

    assert np.all(idx.pop(2) == lines[2])
    assert idx.pop(2) is None
    assert np.all(idx.pop(0) == lines[0])
    assert idx.pop(0) is None
    assert np.all(idx.pop(1) == lines[1])
    assert len(idx) == 0


def test_empty_lines():
    idx = LineIndex(LineCollection())
    with pytest.raises(RuntimeError):
        idx.pop_front()


def test_find_best_join_keeps_angle_limit_after_reindex():
    idx = LineIndex(LineCollection([[0, 10j]] * 61), reverse=True)
    for i in range(32):
        idx.pop(i)

    # All endpoints are still indexed, but most belong to removed lines.
    line = np.array([-10, 0], dtype=complex)
    join = idx._find_best_join(line, 0.2, prepend=False, flip=False, max_angle=np.radians(10))

    assert len(idx.lines) == 29  # the search compacted the index
    assert join == (None, False)
    assert idx._find_best_join(line, 0.2, prepend=False, flip=False) == (0, False)
