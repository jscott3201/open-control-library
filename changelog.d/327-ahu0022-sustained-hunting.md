---
section: Changed
---
- **Breaking (identity):** AHU-0022 reports hunting for as long as it lasts, also when it was
  there from the start. It no longer compares with the unit's own 2 h baseline. A 120 s average
  keeps noise out, and only swings in both directions start the alarm, so a steady cool-down
  stays quiet (#327).
