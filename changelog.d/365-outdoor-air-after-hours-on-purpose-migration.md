---
section: Migration notes
---
- **AHU-0026:** enter which runs open the damper on purpose, the point or hours that show each one
  and its longest time, and read the end of a tenant override from the override. Without one of
  these facts report NO_EVAL. Keep judging plain warm-up and setback: the damper belongs shut. Limit
  an override's length, because one that ends days from now silences the rule. If you do nothing,
  each purge keeps alarming after 15 minutes (#365).
