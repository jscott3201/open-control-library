---
section: Changed
---
- **Engine pin:** Advance `ENGINE_PIN` to `e0f3815f` (0.14.0). Every bundle is emitted, verified and
  stamped again. The engine step moves no `verified.content_id`. It changes results of the five
  rules with a moving average: AHU-0022, HW-0011, SYS-0006, VAV-0005 and VFD-0004 (#346).
