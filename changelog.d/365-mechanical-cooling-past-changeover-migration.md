---
section: Migration notes
---
- **AHU-0034:** enter whether the unit changes over on dry-bulb temperature or on enthalpy. Unbind
  the rule from one that uses enthalpy, and report NO_EVAL if you do not know. If you do nothing,
  such a unit keeps alarming in dry, warm weather while its damper is open on purpose (#365).
