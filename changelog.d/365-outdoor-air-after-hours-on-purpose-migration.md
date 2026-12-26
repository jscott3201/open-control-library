---
section: Migration notes
---
- **AHU-0026:** enter which runs open the damper on purpose, with the facts and the NO_EVAL rule of
  AHU-0018, and read the end of a tenant override from the override. Report NO_EVAL if you cannot
  tell whether one is active. Limit its length, because an end days from now silences the rule. Keep
  judging plain warm-up and setback: the damper belongs shut. If you do nothing, each purge keeps
  alarming after 15 minutes (#365).
