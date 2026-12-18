---
section: Fixed
---
- Correct the event-counter design note: guard mutants are equivalent at the bundle's clock and
  ship with the witnesses; a slower clock witness kills most of them, and one just above the tick
  also kills a removed or halved guard delay (#264).
