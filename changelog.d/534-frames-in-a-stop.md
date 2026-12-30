---
section: Changed
---
- **Rule behaviour:** On CHW-0002, CHW-0003, HW-0006 and HW-0008 the host makes a frame on the sample
  instants only from a stop until every input was read again, with the last settled values. It never
  uses a reading of the stop: one could raise a false alarm or hide a fault for good (#534).
