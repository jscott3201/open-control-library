---
section: Changed
---
- **Breaking (format):** Every receipt now records a second run of each scenario in Checked
  execution, which refuses a division by zero. Its receipt id and `engine_version` move. Engine
  0.13.0 cannot read it, and 0.14.0 refuses an older one (#346).
