---
type: bugfix
---

Fixed crashes, unreadable SVG files, and garbled text on Windows with non-ASCII characters (e.g. in layer or file names). `write`, `read -`, `--history`, and `--include` no longer depend on the system encoding, and command files must now be encoded in UTF-8.
