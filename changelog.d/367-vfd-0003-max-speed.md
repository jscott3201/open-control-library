---
section: Changed
---
- **Rule behaviour:** `max_speed` of VFD-0003 is the highest output of the loop. A maximum that is
  set only in the drive is not entered: the speed then stays below its command, and VFD-0001
  reports that. At a loop limit of 97% or less the rule finds nothing until `max_speed` is set
  (#367).
