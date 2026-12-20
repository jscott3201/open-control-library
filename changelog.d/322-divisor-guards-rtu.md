---
section: Changed
---
- **Breaking (identity):** Guard the divisor of RTU-0005 and RTU-0006 before the division, on
  `yTempDeltaOk`, so a host in Checked execution no longer has a frame refused when outdoor
  and return air read the same. Every output is unchanged for every input (#322).
