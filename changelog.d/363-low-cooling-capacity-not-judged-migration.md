---
section: Migration notes
---
- **RTU-0002:** report NO_EVAL for a stage until its baseline has been measured on the unit. The
  shipped 8 K and 12 K do not count, but `yStageOk` is true with them, so record it for each stage.
  Report NO_EVAL too at another fan speed than the baseline's, and while reheat or heating runs with
  cooling. For 15 minutes after a start, a change of stage or fan speed, or the end of reheat or
  heating, hide the verdict and keep feeding the rule. If you do nothing, a healthy unit can alarm
  (#363).
