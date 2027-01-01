---
type: feature
---

Improved `linemerge` to prefer straight continuations when multiple endpoints are within tolerance, and to try the next suitable line with `--no-flip` when the closest one would need flipping.
Added `--max-angle` to `linemerge` to avoid sharp turns when joining lines. Smaller turns are preferred, with turns up to 1° ranked by distance.
