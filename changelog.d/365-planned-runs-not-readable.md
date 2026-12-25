---
section: Changed
---
- **Rule behaviour:** A warm-up or purge before occupancy that cannot be read makes AHU-0018 and
  AHU-0026 NO_EVAL only for its longest time before the next occupied period. A fault that starts in
  that window is not found. A setback or night purge that cannot be read is NO_EVAL throughout
  (#365).
