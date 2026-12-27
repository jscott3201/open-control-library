---
section: Migration notes
---
- **HW-0004:** State from the design whether the flow of the loop falls with the load and its
  pumps slow down with it. If not, or not known, report NO_EVAL. If so, set
  `min_pump_speed_for_eval` to the highest pump speed at the minimum flow, read with the most
  boilers that run then, plus the error of the speed feedback (2 points if not known), and never
  below 35%. Until that speed is known, report NO_EVAL (#367).
