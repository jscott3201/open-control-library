---
section: Fixed
---
- The simulation harness names each `PlantLoop` with a chiller or a boiler that it does not read. It
  reads chillers of the types `Chiller:Electric:ReformulatedEIR` and `Chiller:Electric:EIR`, and
  heating loops with a name from `HeatSys` or `HW` (#531).
