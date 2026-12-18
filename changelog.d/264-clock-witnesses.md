---
section: Added
---
- Add clock witnesses in `evidence/<ID>/witnesses/`: the rule's graph at another host clock,
  `yFault` and `yWindowValid` stated at every tick, and the mutants it kills, each equivalent at
  the bundle's clock. A rule that declares `yWindowValid` owes two, unless deferred to an issue
  (#264).
