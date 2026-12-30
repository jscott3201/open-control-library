---
section: Fixed
---
- The simulation harness replays CHW-0004 and HW-0004 with the design delta-T from the sizing
  results of the model, not with the shipped value. It reads CHW-0004 at the secondary headers, checks
  that the rule judges there, and prints whether each rule could alarm in the run at all (#529).
