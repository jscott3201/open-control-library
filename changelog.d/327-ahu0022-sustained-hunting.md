---
section: Changed
---
- **Breaking (identity):** AHU-0022 reports hunting for as long as it lasts, also when it was
  there from the start. The comparison with the unit's own 2 h baseline is gone, and a 120 s
  average keeps sensor noise out. It asks for frames of 30 s or less (#327).
