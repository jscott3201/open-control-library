---
section: Migration notes
---
- **AHU-0018:** enter which planned runs each unit has, the longest time of each, 1 to 2 hours for
  warm-up, and the point or hours that show it (a mode that only says "unoccupied" does not count).
  Report NO_EVAL if a fact is missing; for a run just before occupancy that has no point, only in
  its longest time before it. Keep one clock for each run. If you do nothing, every early start
  keeps alarming. A longest time as long as the night hides a run that does not end (#365).
