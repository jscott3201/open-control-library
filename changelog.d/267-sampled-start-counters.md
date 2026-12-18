---
section: Changed
---
- **Breaking (identity):** Move CHW-0009, PMP-0004, RTU-0001 and TOWER-0003 to sampled start
  counters (60 s × 60) with the strict guard. Each gains `yWindowValid` and keeps only its
  start limit. One first-hour scenario per rule now stays clear (#267).
