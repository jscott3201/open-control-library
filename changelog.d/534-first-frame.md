---
section: Changed
---
- **Rule behaviour:** On HP-0002, CHW-0002, CHW-0003, HW-0006, HW-0008, SYS-0009, VAV-0007, VAV-0008
  and VAV-0009 the first frame of a start comes when every input has a reading, and until then the
  verdict is NO_EVAL. `SCHEMA.md` says so for every rule, unless its card has another way (#534).
