---
type: bugfix
---

Fixed `write` failing to infer the plotter page size for HPGL output when the page size differs slightly from the nominal paper size, e.g. because of unit conversion or rounding in an SVG file (including those written by *vpype*)
