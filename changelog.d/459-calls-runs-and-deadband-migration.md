---
section: Migration notes
---
- **RTU-0001, HP-0002, VAV-0003:** keep feeding these rules when a call, a compressor run or the
  deadband mode ends. Start fresh only when the unit was switched off, the controller left heating
  mode, or the air handler stopped. If you do nothing, they can miss their faults for good (#459).
