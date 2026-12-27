---
section: Migration notes
---
- **VFD-0003:** Where the highest output of the loop is limited to 97% or less for good, set
  `max_speed` to that limit. Without it the rule never alarms there, and no other drive rule
  reports it. Do not enter a maximum that is set only in the drive: it holds the speed below the
  command, and VFD-0001 reports that (#367).
