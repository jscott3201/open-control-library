---
section: Migration notes
---
- **AHU-0031:** expect NO_EVAL in two states of a reset: while the setpoint falls at the design
  rate, and at the lowest value, unless the measured speed shows a fan that does not follow. Compare
  the setpoint only with readings since the last fan start, fresh start of the host or gap. If you
  do nothing, a healthy reset keeps alarming (#365, #446).
