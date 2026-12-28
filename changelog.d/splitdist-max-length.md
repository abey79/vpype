---
type: bugfix
---

Fixed `splitdist` creating layers longer than the provided distance: the line that would exceed it now goes to the next layer (a single line longer than the distance is still kept whole)
