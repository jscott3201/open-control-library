---
section: Fixed
---
- Correct the event-counter design note: the guard's no-skip delays keep `delayOnInit = false`,
  FCU-0001's `oldest_interval_omitted` is the one-stage-short mutant, and the AHU-0004 and
  FCU-0001 alarm delay is fixed, not a card parameter (#266).
