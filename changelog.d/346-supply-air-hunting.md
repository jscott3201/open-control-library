---
section: Changed
---
- **Rule behaviour:** Right after a start AHU-0022's raw `yFault` can come much earlier or later
  than on 0.13.0: 7 minutes earlier in one test case, up to 20 earlier or 14 later in replays. All
  of it lies in the 62 minutes without a verdict (#346).
