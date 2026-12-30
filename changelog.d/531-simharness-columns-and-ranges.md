---
section: Fixed
---
- The simulation harness finds each EnergyPlus column by its whole header, and refuses a duplicate, a
  value outside a plausible range, a file cut in its last row and a design temperature in °F that is
  labelled `[C]`. No quoted result changes (#531).
