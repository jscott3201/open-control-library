---
section: Migration notes
---
- **Tower fan proof:** bind TOWER-0007 and TOWER-0008 to the two points of TOWER-0004. The old
  `yFault` was true for either direction, so read `yFault` of both new rules: TOWER-0007 for
  `yFailToStart` and TOWER-0008 for `yUnexpectedRun`. While either of the two alarms, report NO_EVAL
  for TOWER-0001, TOWER-0002 and TOWER-0005, which need a running fan. IDs:
  [registry.json](https://github.com/jscott3201/open-control-library/blob/main/registry.json)
  (#241).
