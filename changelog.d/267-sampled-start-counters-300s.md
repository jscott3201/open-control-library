---
section: Changed
---
- **Breaking (identity):** Move HP-0002 and HW-0001 to sampled start counters (300 s × 12)
  with the strict guard. Each gains `yWindowValid`; `count_window`, `count_scale` and
  `alarm_delay` leave the cards. HW-0001's two-start first-hour scenario now stays clear (#267).
