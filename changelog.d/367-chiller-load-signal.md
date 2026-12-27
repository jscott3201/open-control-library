---
section: Changed
---
- **Rule behaviour:** With motor current as `chiller_load`, CHW-0002 is NO_EVAL unless the reset
  follows that current, and CHW-0007 is NO_EVAL until its `minimum_load` is raised. Both alarmed
  on healthy chillers in replay (#367).
