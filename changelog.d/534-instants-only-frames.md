---
section: Changed
---
- **Rule behaviour:** On SYS-0010, VAV-0007, VAV-0008 and VAV-0009 the host makes one frame on every
  whole multiple of the sample period, with the last reading of every input, and none in between. The
  cards said only that the tick equals the period. A reading in between can raise an alarm (#534).
