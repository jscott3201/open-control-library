---
section: Migration notes
---
- **HW-0001, HP-0002, RTU-0001, TOWER-0003, AHU-0004, FCU-0001, CHW-0009, PMP-0004:**
  If the status comes on a change, the delivery delay must cover how much later than the time of an
  answer its notification can come. Where answers have no time, it must also cover the round trip of
  a read. Measure the delay of such an answer from your question, not from your stamp: with 0 each
  one is late and the verdict stays NO_EVAL. A host that only polls changes nothing. Alarms come
  later by this delay (#533).
