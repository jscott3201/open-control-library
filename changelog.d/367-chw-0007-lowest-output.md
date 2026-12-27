---
section: Changed
---
- **Rule behaviour:** `minimum_load` of CHW-0007 must lie above what `chiller_load` shows at the
  machine's lowest output, where a healthy chiller alarmed. While that output is not known, an
  alarm with `yTooCold` is NO_EVAL, `yFault` included; with motor current the whole rule is
  (#367).
