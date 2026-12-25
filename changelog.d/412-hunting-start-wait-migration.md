---
section: Migration notes
---
- HW-0011, VAV-0005 and VFD-0004: load the new graphs; points and outputs are the same, and the
  ids are in [`registry.json`](https://github.com/jscott3201/open-control-library/blob/main/registry.json).
  The new parameter `startup_wait` is twice the averaging window: re-set it with the window. Report
  NO_EVAL for two windows, not one, after every return to a valid state. The graph covers engine start
  only (#412).
