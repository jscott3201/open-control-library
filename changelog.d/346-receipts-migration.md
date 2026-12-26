---
section: Migration notes
---
- **Move to engine 0.14.0 and this release together.** `oce fetch` 0.14.0 refuses bundles of v0.4.0
  and older, and 0.13.0 refuses these. Replace each stored `engine_version` and receipt id; content
  ids stay. No state snapshot is carried over, so every rule starts fresh: apply each card's
  start-up wait. Add `"provided": []` to `host` in stored `oce/bind/v1` requests (#346).
