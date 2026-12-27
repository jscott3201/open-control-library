---
section: Changed
---
- **Rule behaviour:** CHW-0009 and PMP-0004 have no alarm delay, so an alarm needs readings up to
  60 s apart. A quiet result needs them no further apart than the shortest time on or off, which the
  site enters. Otherwise the verdict is NO_EVAL (#495).
