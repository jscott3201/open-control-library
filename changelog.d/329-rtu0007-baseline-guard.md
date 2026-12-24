---
section: Changed
---
- **Breaking (identity):** RTU-0007 guards its baseline before the division, so no finite
  baseline makes Checked execution refuse a frame. One below the new `min_baseline` (0.1 K)
  raises `yFault` on purpose, and the new output `yBaselineInvalid` is true (#329).
