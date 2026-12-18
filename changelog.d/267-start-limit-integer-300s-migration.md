---
section: Migration notes
---
- **HP-0002, HW-0001:** `max_defrost_frequency` and `max_starts_per_hour` are now Integer
  thresholds (default `4`, was Real). Pass a whole number, `4` and not `4.0`: `oce validate`
  reports a Real value as `parameter-kind-mismatch`. A site that set a fractional value passes
  its floor, which alarms on the same counts because the count is whole and the comparison
  strict (#267).
