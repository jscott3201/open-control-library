---
section: Changed
---
- **Breaking (identity):** Guard HP-0001's divisor before the division, on `yPowerOk`, so a
  host in Checked execution no longer has a frame refused while the compressor is off. Every
  output is unchanged for every input (#322).
