---
type: feature
---

Added a `--keep-points` option to the `read` command (and keyword-only `keep_points=False` parameter to `read_svg`, `read_multilayer_svg`, and `read_svg_by_attributes`) to preserve zero-length SVG paths as two-point lines with identical ends instead of discarding them, and fixed `vpype show` preview rendering of zero-length lines. Polylines, polygons, and curves whose points all coincide were previously always kept; they are now also discarded unless `--keep-points` is used.
