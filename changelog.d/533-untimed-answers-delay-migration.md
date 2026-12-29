---
section: Migration notes
---
- **HW-0001, HP-0002, RTU-0001, TOWER-0003, AHU-0004, FCU-0001, CHW-0009, PMP-0004:**
  If the status comes on a change and the answer of a read has no time, raise the delivery delay from 0.
  It must cover the round trip of a read and how much later than the answer the notification can come.
  With 0 every answer is late and the verdict stays NO_EVAL. Alarms come later by this delay (#533).
