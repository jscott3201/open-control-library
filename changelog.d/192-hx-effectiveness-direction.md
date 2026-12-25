---
section: Fixed
---
- **Dictionary:** hx `Heat_Exchanger_Effectiveness` is no longer called sign-independent. Check that
  heat flows from the warmer inlet to the cooler one before taking the magnitude, and give no value
  if it does not, if the direction is unknown, or if the inlets are equal (#192).
