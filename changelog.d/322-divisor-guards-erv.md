---
section: Changed
---
- **Breaking (identity):** Guard ERV-0001's divisor before the division, on `yTempDeltaOk`, so
  a host in Checked execution no longer has a frame refused when exhaust and entering outdoor
  air read the same. Every output is unchanged for every input (#322).
