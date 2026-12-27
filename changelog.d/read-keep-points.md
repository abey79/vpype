---
type: feature
---

Added a `--keep-points` option to the `read` command (and `keep_points=False` parameter to `read_svg`, `read_multilayer_svg`, and `read_svg_by_attributes`) to preserve zero-length SVG paths as single-point segments instead of discarding them
