---
section: Changed
---
- **Breaking (identity):** Guard CHW-0001's divisor before the division, on `yTonsOk`, so a
  host in Checked execution no longer has a frame refused at zero tons. Every output is
  unchanged for every input (#322).
