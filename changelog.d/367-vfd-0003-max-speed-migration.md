---
section: Migration notes
---
- **VFD-0003:** Where the highest speed of the loop or the drive is set below 97% for good, set
  `max_speed` to it. The description of `max_speed` asked for this already. Without it the rule
  never alarms there, and no other drive rule reports it (#367).
