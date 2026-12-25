---
section: Migration notes
---
- **Tower fan proof:** bind TOWER-0007 and TOWER-0008 to the two points of TOWER-0004. The old
  `yFault` was true for either direction, so read `yFault` of both new rules: TOWER-0007 for
  `yFailToStart` and TOWER-0008 for `yUnexpectedRun`. As before, the rules that need a running fan
  are NO_EVAL while TOWER-0007 alarms, and stay judged while TOWER-0008 alarms. IDs:
  [registry.json](https://github.com/jscott3201/open-control-library/blob/main/registry.json)
  (#241).
