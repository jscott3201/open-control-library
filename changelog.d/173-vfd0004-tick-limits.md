---
section: Fixed
---
- **Rule behaviour:** VFD-0004 takes any fixed tick from 0.5 s to below 150 s; the 14.3 s limit on its
  card and in the pump playbook was wrong. Set `count_scale` to 900 divided by the tick in seconds.
  Left at 15 on a 5 s tick, the rule misses hunting. IDs are unchanged (#173).
