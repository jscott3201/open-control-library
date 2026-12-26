---
section: Migration notes
---
- **RTU-0005 and RTU-0006:** enter each unit's design fraction, or report NO_EVAL. Where supply
  airflow changes, RTU-0005 takes the highest healthy fraction, and misses a moderate excess at
  full airflow; RTU-0006 takes the lowest; at 0.05 or less RTU-0006 is NO_EVAL. For RTU-0006,
  enter whether the unit has demand ventilation and the point that shows it, or report NO_EVAL. If
  you do nothing, healthy units far from 0.15 keep alarming (#366).
