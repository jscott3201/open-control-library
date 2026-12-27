---
section: Changed
---
- **Rule behaviour:** With motor current as `chiller_load`, or a part load that is not checked,
  CHW-0002 is NO_EVAL unless the reset follows that signal. A healthy reset alarmed when the
  condenser water changed. CHW-0005 and CHW-0006 may use it as it is, and say why (#367).
