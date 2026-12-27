---
section: Changed
---
- **Rule behaviour:** HP-0002, RTU-0001 and TOWER-0003 need readings no further apart than the
  shortest time on or off, which the site enters. Without it, or after a longer gap, a quiet result
  is NO_EVAL. An alarm is too after a pause longer than the alarm delay (#495).
