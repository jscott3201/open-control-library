---
section: Changed
---
- **Rule behaviour:** CHW-0004 needs the lowest flow of the loop, as a share of its design flow.
  With constant flow a healthy plant alarmed between 40% and 50% load, so `min_load_for_eval` is
  at least 60% there, and also where the flow is not known (#367).
