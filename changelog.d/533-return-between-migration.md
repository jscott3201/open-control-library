---
section: Migration notes
---
- **HW-0001, HP-0002, RTU-0001, TOWER-0003, AHU-0004, FCU-0001, CHW-0009, PMP-0004:**
  Let a notification explain an answer only if none that reports the value held before the answer lies
  between the two, also one that arrived too late to be used. Without this check a real stop can go as
  a dropout, and an alarm is missed: in replay TOWER-0003 then never alarmed on a fan that it has to
  report (#533).
