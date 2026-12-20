---
section: Changed
---
- **Breaking (identity):** Guard HW-0002's divisor before the division, on `yFuelOk`, so a
  host in Checked execution no longer has a frame refused while the burner is off. Every
  output is unchanged for every input (#322).
