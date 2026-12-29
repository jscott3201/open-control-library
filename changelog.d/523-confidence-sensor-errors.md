---
section: Changed
---
- `SCHEMA.md`: `HIGH` now also means that no other fault gives the alarm. A sensor error of ordinary
  size that can give it on a healthy unit is a reason for `MEDIUM`; an outright failure, two errors
  at once or a wrongly entered site value is none (#523).
