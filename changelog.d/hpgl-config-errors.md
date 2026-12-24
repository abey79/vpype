---
type: bugfix
---

Fixed `write` crashing with a traceback or displaying a misleading error when writing to HPGL with a missing or unknown device, or an unknown or undefined paper size; it now reports a regular usage error (listing the available values where applicable) and exits with a non-zero status
