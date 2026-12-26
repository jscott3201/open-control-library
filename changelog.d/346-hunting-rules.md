---
section: Changed
---
- **Rule behaviour:** On engine 0.14.0 a reading counts in a moving average from the next frame on.
  AHU-0022, HW-0011, VAV-0005 and VFD-0004 can start or end an alarm a few frames earlier or later.
  No expected result changed (#346, #276).
