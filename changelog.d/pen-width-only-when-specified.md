---
type: bugfix
---

Fixed `read` setting the `vp_color` and `vp_pen_width` properties to black and 1px when the SVG does not specify a `stroke` or `stroke-width`; they are now left unset, so the defaults of the viewer and `write` apply (e.g. a different color for each layer), and expressions using them (e.g. `_pen_width` in `forlayer`) must handle missing values
