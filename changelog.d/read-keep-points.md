---
type: feature
---

Added a `--keep-points` option to the `read` command (and keyword-only `keep_points=False` parameter to `read_svg`, `read_multilayer_svg`, and `read_svg_by_attributes`) to preserve zero-length SVG paths as two-point lines with identical ends instead of discarding them, and fixed `vpype show` preview rendering of zero-length lines. This also made the handling of dots consistent for polylines, polygons, and curves with repeated points.
