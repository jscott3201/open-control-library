---
section: Added
---
- Add `tools/sampled_counter.py`, which writes a rule's sampled event counters, the
  strict guard with `yWindowValid` and three register mutants per lane. A gate step
  replays its PMP-0004 output with the pinned engine. No shipped rule changes (#263).
