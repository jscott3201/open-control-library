---
section: Changed
---
- AHU-0029's card: set `econ_damper_threshold` for each unit, above its highest minimum position. A
  healthy unit in heating with a 35% minimum alarms at the default of 30%. The rule reads commands,
  so a stuck valve is no longer listed as a cause (#206).
