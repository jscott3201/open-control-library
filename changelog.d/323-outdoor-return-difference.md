---
section: Changed
---
- **Breaking (identity):** AHU-0017 and AHU-0034 judge only while outdoor and return air are more
  than 6.0 °C apart, and publish that as `yTempDeltaOk`. Both alarmed at 1.5 °C, which the error of
  two sensors can make alone. The alarm delay starts over when the difference returns (#323).
