---
section: Migration notes
---
- **CHW-0004:** With only motor current, enter how far it reads above the output at a load of f ×
  (50% + margin): the highest value over the condenser water temperatures in use.
  `min_load_for_eval` is that load plus this excess, at least 40%. There is no verdict until then,
  nor while more than one chiller runs. Why: at 5.6 K design, 0.5 K sensor error and a 40% floor,
  a healthy loop alarms if the current reads 1 point too high at f = 0.67, 5 at 0.6, 11 at 0.5 or
  23 at 0.3 (#367).
