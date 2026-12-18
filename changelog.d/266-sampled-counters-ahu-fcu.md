---
section: Changed
---
- **Breaking (identity):** Move AHU-0004 and FCU-0001 to sampled state-change counters with
  the strict guard. Each gains `yWindowValid`, which replaces FCU-0001's `yWindowFull`, and
  keeps only `os_max`; inputs are unchanged. AHU-0004 alarms 35 min later on a thrash from
  start (#266).
