---
section: Migration notes
---
- **HP-0002, AHU-0004, FCU-0001:** HP-0002: read every 60 s, enter the shortest time between two
  defrosts, and show NO_EVAL for 5700 s after two readings further apart than it or than 300 s.
  AHU-0004 and FCU-0001: take out a mode that returns to the one before it within a set time, shorter
  than the shortest state (start with 30 s), and show the count. With readings further apart than that
  time, take nothing out (#500).
