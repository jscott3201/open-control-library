---
section: Migration notes
---
- **AHU-0014:** load the new graph; points and outputs are the same, and the ID is in
  [`registry.json`](https://github.com/jscott3201/open-control-library/blob/main/registry.json). A
  site's own `coil_drop_threshold` that adds the fan rise goes down by twice that rise. One without
  the term is right only if the fan is not between the two sensors; else take the rise off. Use the
  smallest rise of a variable-speed fan. Expect new alarms and check MAT and SAT first (#208).
