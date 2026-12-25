---
section: Migration notes
---
- **VAV-0001, VAV-0002, AHU-0019, AHU-0035:** set `ventReq.k` to the lowest primary airflow, or
  right boxes still alarm. Take the satisfied share over the other zones in occupied mode; below
  three report NO_EVAL, or a loop of three alarms. Count reheat above 10%, boxes without a coil in
  the divisor. If you do nothing, a rogue zone among five stays silent, and a count above 5% makes
  AHU-0019 alarm more easily and AHU-0035 less, one above 50% the reverse (#364).
