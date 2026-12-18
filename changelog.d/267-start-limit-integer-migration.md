---
section: Migration notes
---
- **CHW-0009, PMP-0004, RTU-0001, TOWER-0003:** `max_starts` and `max_starts_per_hour` are now
  Integer thresholds (defaults `3`, `4`, `6` and `5`, were Real). Pass a whole number, `3` and
  not `3.0`: `oce validate` reports a Real value as `parameter-kind-mismatch`. A site that set a
  fractional value passes its floor, which alarms on the same counts because the count is whole
  and the comparison strict (#267).
