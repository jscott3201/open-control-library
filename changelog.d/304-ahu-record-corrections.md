---
section: Changed
---
- **Dictionary:** Drop the derivation from ahu `Operating_Mode_Status`: it is a
  direct reading, so bind the point and remove any recipe. Set `s223` to null on
  `Zone_Damper_Open_Fraction`, the two `Zone_Damper_Command` averages and
  `Cooling_Coil_Valve_Command_Baseline` (#304).
