---
section: Changed
---
- **Breaking (identity):** RTU-0007 guards its baseline before the division, so Checked
  execution accepts every frame. A baseline below the new `min_baseline` (0.1 K), zero and
  negative values included, raises `yFault` on purpose and sets the new output
  `yBaselineOk` false (#329).
