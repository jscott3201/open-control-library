---
section: Migration notes
---
- **HW-0001, RTU-0001, CHW-0009, PMP-0004:** Enter the longest delivery delay (0 if you stamp on
  receipt, but see #533) and send each frame that much later than the time it carries. Do not use a reading that
  arrives later than that. On a change-of-value point, subscribe first, then read (#513).
