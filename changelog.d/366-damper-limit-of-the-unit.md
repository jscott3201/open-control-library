---
section: Changed
---
- **Rule behaviour:** Judge RTU-0004 only with the unit's own `min_oa_margin`. A healthy unit with
  a 30% minimum alarmed after 30 minutes. Where the minimum moves, it is NO_EVAL at the present
  minimum in warm weather, so a minimum raised by a CO2 sensor stuck high is not found (#366).
