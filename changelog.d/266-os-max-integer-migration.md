---
section: Migration notes
---
- **AHU-0004, FCU-0001:** `os_max` is now an Integer threshold (default `7`, was Real `7.0`).
  Pass a whole number: `oce validate` reports a Real value, `7.0` included, as
  `parameter-kind-mismatch`. A site that set a fractional value passes its floor, which alarms
  on the same counts because the count is whole and the comparison strict (`count > 7.5` is
  `count > 7`) (#266).
