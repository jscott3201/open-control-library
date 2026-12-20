---
section: Changed
---
- **Breaking (identity):** Guard the AHU-0006, AHU-0021 and AHU-0030 divisor on
  `yTempDeltaOk` before the division, so Checked execution accepts frames where outdoor and
  return air match. AHU-0006's `zero_denominator_infinite_fraction_silent` scenario is now
  `zero_denominator_divide_guard` (#322).
