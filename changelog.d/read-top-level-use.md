---
type: bugfix
---

Fixed `read` dropping the geometries of `<use>` elements that are not inside a group; they are now imported in layer 1, like other top-level elements
