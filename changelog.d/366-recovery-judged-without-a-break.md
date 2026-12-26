---
section: Changed
---
- **Rule behaviour:** A quiet ERV-0001 is NO_EVAL, not healthy, until it was judged for 30 minutes
  without a break. Where a frost control comes on more often than that, or its status is stuck on,
  a dead wheel is not found; it used to read healthy (#366).
