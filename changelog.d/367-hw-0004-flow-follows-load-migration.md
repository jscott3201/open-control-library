---
section: Migration notes
---
- **HW-0004:** State from the design whether the flow of the loop falls with the load. If it does
  not, or this is not known, report NO_EVAL. If it does, set `min_pump_speed_for_eval` to the
  highest pump speed at the minimum flow plus the error of the speed feedback (2 points if not
  known), and never below 35%. Until that speed is known, report NO_EVAL (#367).
