---
section: Migration notes
---
- **ERV-0005:** check `minimum_evaluable_flow` on every unit against half of the lowest flow that
  one fan moves alone, and lower it where it is not below that. If the sensors do not allow it,
  expect NO_EVAL for a dead fan at low flow. If you do nothing, a dead fan can read as NO_EVAL
  (#366).
