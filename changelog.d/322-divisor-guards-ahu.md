---
section: Changed
---
- **Breaking (identity):** Guard the divisor of AHU-0006, AHU-0021 and AHU-0030 before the
  division, on `yTempDeltaOk`, so a host in Checked execution no longer has a frame refused
  when outdoor and return air read the same. Every output is unchanged for every input (#322).
