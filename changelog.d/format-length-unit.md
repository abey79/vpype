---
type: bugfix
---

Fixed `vpype.format_length()` choosing unusual units when used with a unit system (e.g. 11 inches were formatted as `0.917ft`), and using inconsistent precision for negative lengths

* `metric` uses mm, then cm from 1cm, m from 1m, and km from 1km.
* `imperial` uses in, then ft from 36in, and mi from 1mi. Yards are no longer chosen automatically, and are removed from `vpype.UNIT_SYSTEMS["imperial"]`. They remain available as an explicit unit.
* With `full_precision=False`, trailing zeros are no longer included (e.g. `210mm` instead of `210.000mm`).
