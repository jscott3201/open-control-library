---
section: Migration notes
---
- **AHU-0026:** know which runs open the damper on purpose, read when each is under way and enter
  its longest time, as for AHU-0018. Report NO_EVAL inside that time and until a timed tenant
  override ends, then start fresh. If you do not know, report NO_EVAL. Keep judging plain warm-up
  and setback: the damper belongs shut. If you do nothing, each purge keeps alarming after 15
  minutes (#365).
