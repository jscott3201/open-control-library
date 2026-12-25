---
section: Changed
---
- **Rule behaviour:** Report NO_EVAL for AHU-0031 while a reset setpoint is no more than 2 Pa above
  the lowest value that commissioning found the zones need. A reset at rest there, with every damper
  below 50%, alarmed after 30 minutes. A setpoint without a reset is always judged (#365).
