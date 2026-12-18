---
section: Added
---
- Add replay witnesses, `replay-<name>.json` beside clock witnesses: an explicit frame list with
  `yFault` and `yWindowValid` stated at every frame, run through `oce verify --commission`, and
  the mutants it kills, which the rule's clock witnesses must not kill. No shipped rule changes
  (#265).
