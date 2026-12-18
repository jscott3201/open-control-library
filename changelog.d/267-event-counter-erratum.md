---
section: Fixed
---
- Correct the event-counter design note: W + 2·Ts bounds start-up NO_EVAL only on a host at
  Ts, a faster host can add up to two frames, a start inside the first sample period is a start
  at another time, and PMP-0004's `SampleTrigger` mutant is now run and caught (#267).
