---
section: Fixed
---
- **Dictionary:** hx `Heat_Exchanger_Effectiveness` is no longer called sign-independent. Check
  the direction before you use the magnitude: give no value if heat does not clearly flow from the
  warmer inlet to the cooler one, or if the inlets are equal or closer than the commissioned
  separation (#192).
