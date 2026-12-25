---
section: Migration notes
---
- **Fan proof rules:** bind both successors to the same two points. The old `yFault` was true for
  either direction, so read `yFault` of both new rules: AHU-0040, FCU-0008 or FPB-0007 for
  `yFailToStart`, and AHU-0041, FCU-0009 or FPB-0008 for `yUnexpectedRun`. As before, the rules that
  need a running fan are NO_EVAL while either AHU rule, FCU-0008 or FPB-0007 alarms, and stay judged
  while FCU-0009 or FPB-0008 alarms. IDs:
  [registry.json](https://github.com/jscott3201/open-control-library/blob/main/registry.json)
  (#209).
