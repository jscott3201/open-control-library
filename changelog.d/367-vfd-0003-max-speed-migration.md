---
section: Migration notes
---
- **VFD-0003:** Where the highest output of the loop is limited to 97% or less for good, set
  `max_speed` to that limit. Do the same for a maximum that is set only in the drive if it lies no
  more than 5 points below that output (`speed_error_threshold` of VFD-0001), so at 95 to 97% for
  a loop that goes to 100%. Without it no drive rule reports these cases. Do not enter a maximum
  further below: VFD-0001 reports it (#367).
