---
section: Changed
---
- **Rule behaviour:** An alarm of HP-0002 counts only while no two readings are further apart than
  the smaller of 300 s and the shortest time between two defrosts (300 s until it is entered). After a
  longer gap an alarm and a quiet result are NO_EVAL for 5700 s (#500).
