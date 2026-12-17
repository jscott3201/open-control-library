---
section: Added
---
- Propose an [event counter design](https://github.com/jscott3201/open-control-library/blob/development/docs/design/event-counters-under-cdl-event-semantics.md)
  for the 11 rules that average a one-frame pulse: a sampled sliding count, exact at each card's
  tick in CDL and the Engine, with a guard that reports NO_EVAL when a host merges sample
  instants (#260).
