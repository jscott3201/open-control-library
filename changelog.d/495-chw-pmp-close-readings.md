---
section: Changed
---
- **Rule behaviour:** CHW-0009 and PMP-0004 have no alarm delay, so with readings further apart than
  60 s the verdict is NO_EVAL altogether. A quiet result also needs readings no further apart than
  the shortest times on and off, which the site enters: the smaller of the two holds (#495).
