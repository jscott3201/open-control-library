---
section: Changed
---
- **Rule behaviour:** On HW-0001, HP-0002, RTU-0001, TOWER-0003, AHU-0004, FCU-0001, CHW-0009 and
  PMP-0004 the host makes a frame on every sample instant and one for each reading. Two hosts with the
  same readings and the same zero of time then reach the same verdict. The duty ends in 0.8.0 (#513).
