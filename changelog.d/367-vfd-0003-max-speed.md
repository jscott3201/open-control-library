---
section: Changed
---
- **Rule behaviour:** `max_speed` of VFD-0003 is the highest output of the loop, or a maximum in
  the drive that VFD-0001 is too coarse to see (up to 5 points below that output). One further
  below is VFD-0001's. At 97% or less the rule finds nothing until `max_speed` is set (#367).
