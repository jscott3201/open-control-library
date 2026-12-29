---
section: Migration notes
---
- **HP-0002:** Read every 60 s, and enter the shortest defrost and the shortest time between two. After
  two readings further apart than the smaller of 300 s and the time between, show NO_EVAL for 5700 s,
  for an alarm and a quiet result. A quiet result also needs both times entered and, in those 5700 s, no
  gap longer than the shortest defrost (#500).
