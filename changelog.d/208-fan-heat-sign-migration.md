---
section: Migration notes
---
- **AHU-0014:** load the new graph; points and outputs are the same, and the ID is in
  [`registry.json`](https://github.com/jscott3201/open-control-library/blob/main/registry.json). A
  site's own `coil_drop_threshold` becomes the root sum of squares of its two sensor errors minus its
  smallest fan rise; without a fan between the two sensors, leave the fan rise out. A site that took
  the old card's retune of 2.1623 already has it. Expect new alarms and check MAT and SAT first
  (#208).
