---
section: Changed
---
- **Rule behaviour:** AHU-0004 and FCU-0001 need readings no further apart than the shortest time
  in one state, which the site enters. Without it, or after a longer gap, a quiet result is NO_EVAL.
  An alarm stays valid while the alarm delay is as long as the window (#495).
