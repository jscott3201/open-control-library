---
section: Changed
---
- **Rule behaviour:** HW-0001 needs frames no further apart than the shortest time that the burner
  stays on or off. Slower frames lose starts, so 12 starts an hour could stay unseen at 300 s.
  With slower frames an alarm still counts, but a quiet result is NO_EVAL (#367).
