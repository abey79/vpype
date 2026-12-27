---
type: bugfix
---

Fixed the help of `write --layer-label`, whose `"Pen %d"` example failed with an expression substitution error; the percent character must be doubled (`"Pen %%d"`)
