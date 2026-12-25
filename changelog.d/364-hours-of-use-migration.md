---
section: Migration notes
---
- **SYS-0003, SYS-0004, SYS-0008:** enter the hours of use, their end date and this year's holidays
  (an empty list if there are none). Without valid hours report NO_EVAL; SYS-0008 still judges
  condition 1, so feed it FALSE. Lights have no input for planned time, so cleaning must be inside
  the hours. A timed tenant override counts as use. If you do nothing, a fan on a 24-hour schedule
  stays silent. All IDs stay; the three graph files have a new hash (#364).
