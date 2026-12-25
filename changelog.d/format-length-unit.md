---
type: bugfix
---

Fixed `vpype.format_length()` choosing too large a unit for some lengths when used with a unit system (e.g. 11 inches are now formatted as `11.000in` instead of `0.917ft`)
