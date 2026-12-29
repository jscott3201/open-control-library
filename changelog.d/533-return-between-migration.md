---
section: Migration notes
---
- **HW-0001, HP-0002, RTU-0001, TOWER-0003, AHU-0004, FCU-0001, CHW-0009, PMP-0004:**
  Let a notification explain an answer only if none that reports the value held before the answer lies
  between the two, also one that arrived too late to be used. A real stop can still go as a dropout,
  and an alarm be missed, where its notification is lost and another one with the same value comes
  within the delivery delay after the answer. Keep that delay as short as the site allows (#533).
