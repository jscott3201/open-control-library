---
section: Migration notes
---
- **AHU-0031:** enter for each unit whether the duct pressure setpoint is reset and, if so, the
  lowest setpoint its zones need, from commissioning. Do not copy the controller's lower limit
  unchecked: one left at the old fixed value would hide the fault. Without these facts report
  NO_EVAL. If you do nothing, a reset that has done its work keeps alarming at low load (#365).
