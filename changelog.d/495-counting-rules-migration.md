---
section: Migration notes
---
- **HP-0002, AHU-0004, FCU-0001, RTU-0001, TOWER-0003, CHW-0009, PMP-0004:** The first three miss
  real cycling most easily, at frames of 300 or 180 s. Enter each unit's shortest time on and off, or
  in one state. Until then, and after readings further apart, a quiet result is NO_EVAL for 61 to
  125 min (see the card). An alarm is too after a pause longer than the alarm delay (HP-0002,
  RTU-0001, TOWER-0003) or than 60 s (CHW-0009, PMP-0004) (#495).
