---
type: bugfix
---

Fixed `layout --fit-to-margins` turning a vertical line into NaN coordinates with the `tight` size, and a single point with any size. Nearly vertical or horizontal lines are also no longer collapsed to a point with the `tight` size
