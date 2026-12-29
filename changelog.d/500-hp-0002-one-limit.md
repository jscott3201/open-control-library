---
section: Changed
---
- **Rule behaviour:** Slow readings could make HP-0002 alarm on a sound unit. An alarm now counts only
  while no two readings are further apart than the smaller of 300 s and the shortest time between two
  defrosts (300 s until entered). After a longer gap the rule is NO_EVAL for 5700 s (#500).
