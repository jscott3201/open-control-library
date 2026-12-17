---
section: Added
---
- Propose an [event counter design](https://github.com/jscott3201/open-control-library/blob/development/docs/design/event-counters-under-cdl-event-semantics.md)
  for the 11 rules that average a one-frame pulse: a sampled sliding count at each card's tick, a
  host clock condition, and a guard that reports NO_EVAL after a skipped sample instant for as long
  as the window or its persistence could be wrong (#260).
