---
section: Changed
---
- **Rule behaviour:** If a unit also locks free cooling out on enthalpy or on the difference to return
  air, RTU-0004 is NO_EVAL while that applies (or if you cannot tell) and outdoor air is not above
  `econ_relock_temp`; start it fresh after that. Above it, an open damper is still a fault (#205).
