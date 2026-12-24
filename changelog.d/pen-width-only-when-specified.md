---
type: bugfix
---

Fixed `read` setting the `vp_pen_width` property to the CSS default (1.0) for SVG elements that do not specify a `stroke-width`; the property is now only set when a `stroke-width` is actually specified
