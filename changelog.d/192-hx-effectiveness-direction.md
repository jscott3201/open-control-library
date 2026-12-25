---
section: Fixed
---
- **Dictionary:** hx `Heat_Exchanger_Effectiveness` is no longer called sign-independent. Before
  you take the magnitude, check the direction. Give no value if heat does not flow from the warmer
  inlet to the cooler one, or if the inlets are equal, or closer than the commissioned separation
  (#192).
