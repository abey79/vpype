---
type: bugfix
---

Fixed the `**` wildcard of `forfile` and of the `glob()` expression function, which now matches files in any number of nested directories, including none, instead of exactly one. Existing scripts that use `**` may match more files.
