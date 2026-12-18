---
section: Added
---
- Record the decided [event counter design](https://github.com/jscott3201/open-control-library/blob/development/docs/design/event-counters-under-cdl-event-semantics.md)
  for the 11 rules that average a one-frame pulse: a sampled sliding count at each card's
  commissioned tick, a host clock condition, a strict guard with a new `yWindowValid` output, the
  retirement of the tick bands, and a build plan in PR-sized steps (#260).
