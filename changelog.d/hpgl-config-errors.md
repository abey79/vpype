---
type: bugfix
---

Fixed `write` crashing with a traceback or displaying a misleading error when writing to HPGL with a missing or unknown device, or an unknown paper size; it now reports a regular usage error listing the available values
