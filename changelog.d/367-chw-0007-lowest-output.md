---
section: Changed
---
- **Rule behaviour:** `minimum_load` of CHW-0007 must lie above what `chiller_load` shows at the
  machine's lowest output. At the default of 20% a healthy chiller that cannot unload further
  alarmed with motor current, and with the cooling output if its lowest output is above 20%
  (#367).
