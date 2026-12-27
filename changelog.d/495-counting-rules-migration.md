---
section: Migration notes
---
- **HP-0002, AHU-0004, FCU-0001, RTU-0001, TOWER-0003, CHW-0009, PMP-0004:** Enter each unit's
  shortest time on and off, or in one state. A quiet result is NO_EVAL until then, and for 61 to 125
  min (see the card) after two readings further apart than that. An alarm is too after a gap above
  the alarm delay (HP-0002, RTU-0001, TOWER-0003), above the time between two defrosts (HP-0002; 300
  s until entered) or above 60 s (CHW-0009, PMP-0004: no verdict at all) (#495).
