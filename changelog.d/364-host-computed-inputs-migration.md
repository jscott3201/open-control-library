---
section: Migration notes
---
- **Host-computed inputs:** all IDs stay. SYS-0003, SYS-0004, SYS-0008: enter the hours of use.
  VAV-0002: leave out the judged zone. VAV-0001: set `ventReq.k` to the lowest primary airflow.
  AHU-0019, AHU-0035: count above 10%. CHW-0001: take load from cooling output and fit all four
  coefficients again. A host that does nothing keeps its verdicts: a 24-hour fan, a rogue zone among
  five and a worn chiller stay silent, and boxes with a right minimum still alarm (#364).
