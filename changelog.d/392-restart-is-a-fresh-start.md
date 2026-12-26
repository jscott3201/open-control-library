---
section: Changed
---
- **Rule behaviour:** For AHU-0027, HP-0001, VAV-0010, VAV-0002 and AHU-0035, a restart is a fresh
  start, and their delays run in full again. A host that restores the saved state without a missed
  frame may go on from where it was. `SCHEMA.md` gives the conditions (#392).
