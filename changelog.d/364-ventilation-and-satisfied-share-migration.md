---
section: Migration notes
---
- **VAV-0001, VAV-0002:** set `ventReq.k` to the lowest primary airflow that the zone needs for
  ventilation, in L/s. The box's own minimum setting there silences VAV-0001. Compute
  `Satisfied_Zone_Fraction` over the other occupied zones on the loop. With fewer than three other
  occupied zones report NO_EVAL, or a loop of three alarms. If you do nothing, boxes with a right
  minimum still alarm and a rogue zone among five stays silent (#364).
