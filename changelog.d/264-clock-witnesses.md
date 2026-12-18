---
section: Added
---
- Add clock witnesses in `evidence/<ID>/witnesses/`: the rule's graph at another host clock,
  `yFault` and `yWindowValid` stated at every tick, and the mutants it kills. A rule that
  declares `yWindowValid` owes a faster and a slower witness unless deferred to an issue
  (#264).
