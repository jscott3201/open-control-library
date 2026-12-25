---
section: Changed
---
- **Rule behaviour:** VAV-0001 reads `ventilation_requirement` as the lowest primary airflow a zone
  needs for ventilation, not its outdoor air. By the simplified procedure of ASHRAE 62.1 that is 1.5
  times as much, so a box set just above it no longer alarms (#364).
