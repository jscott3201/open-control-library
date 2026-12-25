---
section: Changed
---
- **Breaking (identity):** RTU-0002 reports low cooling capacity, not a fouled coil. It reads mixed air
  instead of return air, so a healthy unit no longer alarms in hot weather and a weak one no longer
  hides in cool weather. A stage counts as mapped from a baseline of 1.2 K, not any above 0 (#363).
