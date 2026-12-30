---
section: Changed
---
- **Rule behaviour:** On CHW-0002, CHW-0003, HW-0006 and HW-0008 the host makes a frame on the sample
  instants only during a stop and until the plant has settled, with the last settled values. It never
  uses a reading of that time: one could raise a false alarm or hide a fault for good (#534).
