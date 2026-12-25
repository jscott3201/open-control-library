---
section: Migration notes
---
- **AHU-0025:** enter the facts of AHU-0016, and whether the unit has an airside economizer in
  service or takes in outdoor air only. Without one of these, report NO_EVAL: below
  `cooling_lockout_temp` for freeze protection and the economizer, always for the others. Raise
  `heating_lockout_temp` on a unit that heats to neutral supply air. If you do nothing, units
  without an economizer keep alarming whenever they cool in cold weather (#365).
