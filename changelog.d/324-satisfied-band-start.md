---
section: Changed
---
- **Breaking (identity):** VAV-0003 counts a zone as satisfied from its heating setpoint plus
  `zone_deadband` (21.5 °C at a setpoint of 21 °C), not minus. It no longer alarms on a zone that a
  working loop holds at its heating setpoint, during warm-up or for hours in cold weather (#324).
