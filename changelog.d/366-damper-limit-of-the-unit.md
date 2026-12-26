---
section: Changed
---
- **Rule behaviour:** Judge RTU-0004 only with the unit's own `min_oa_margin`; a healthy unit with
  a 30% minimum alarmed after 30 minutes. Where the minimum moves, it is NO_EVAL at the present
  minimum. In mild weather, an economizer switched off is not found there (#366).
