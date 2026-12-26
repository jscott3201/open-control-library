---
section: Changed
---
- **Rule behaviour:** In each run, a quiet HP-0001 is NO_EVAL, not healthy, until the run was
  judged for the whole 60 minutes, which takes a run of more than 75. A unit that cycles or
  defrosts more often never gets a verdict, however low its COP (#366).
