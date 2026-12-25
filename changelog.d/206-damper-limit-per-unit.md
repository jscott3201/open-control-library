---
section: Changed
---
- AHU-0029's card: set `econ_damper_threshold` for each unit, above its highest minimum position. A
  healthy unit in heating with a 35% minimum alarms at the default of 30%. The rule reads commands,
  so an alarm can point at a loop that makes up for a stuck or leaking valve (#206).
