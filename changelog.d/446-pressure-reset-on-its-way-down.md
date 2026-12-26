---
section: Changed
---
- **Rule behaviour:** Report NO_EVAL for AHU-0031 while a reset lowers its setpoint, for as long as
  a healthy fall takes by design, or 90 minutes. A fall from 450 to 125 Pa alarmed after 30 minutes.
  A trim that is ten times too small is found after 93 minutes instead of 30 (#446).
