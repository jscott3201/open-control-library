---
section: Migration notes
---
- **HP-0002, AHU-0004, FCU-0001, RTU-0001, TOWER-0003, CHW-0009, PMP-0004:** Enter each unit's
  shortest time on and off, or in one state. A quiet result is NO_EVAL until then, and for 61 to 125
  min (see the card) after two readings further apart than that. An alarm is too after a gap above
  the alarm delay (RTU-0001, TOWER-0003) or above 60 s (CHW-0009, PMP-0004: no verdict at all). The
  limit for an alarm of HP-0002 has its own entry (#495).
