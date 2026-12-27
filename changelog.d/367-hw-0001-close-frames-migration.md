---
section: Migration notes
---
- **HW-0001:** Enter each burner's shortest time on and off. If two readings that the rule really
  used lie further apart than the shorter one, a quiet result is NO_EVAL until 4800 s after the
  last such gap; without the times it always is. After a pause longer than the alarm delay (900 s
  as shipped) an alarm is NO_EVAL too, for the same time. Add two frame intervals if you frame
  faster than every 300 s. Polls and frames on separate timers can add up (#367).
