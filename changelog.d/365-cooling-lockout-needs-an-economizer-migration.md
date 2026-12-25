---
section: Migration notes
---
- **AHU-0025:** enter for each unit whether it has an airside economizer and whether that is in
  service. If not, or if you do not know, report NO_EVAL while outdoor air is below
  `cooling_lockout_temp` (10 °C) and judge the rule as before above it. If you do nothing, units
  without an economizer keep alarming whenever they cool in cold weather (#365).
