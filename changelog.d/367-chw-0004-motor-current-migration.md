---
section: Migration notes
---
- **CHW-0004:** With only motor current, or a part load that you have not checked, enter how far
  it reads above the output at a load of f × (50% + margin): the highest value over the condenser
  water temperatures in use. `min_load_for_eval` is that load plus this excess, at least 40%. No
  verdict until then, nor while more than one chiller runs. Why: at the shipped 40% a healthy loop
  alarms if the signal reads 1 point too high at f = 0.67, or 5 at 0.6 (5.6 K design, 0.5 K sensor
  error) (#367).
