---
section: Fixed
---
- AHU-0018, AHU-0041, SYS-0004, SYS-0008 and `exhaust-fan-schedule-misalignment` ask for metered
  fan power; the cube of speed is an estimate along a fixed system curve. `proof-of-operation` drops
  the cube for measured power. VAV-0002 no longer cubes a pressure (#493).
