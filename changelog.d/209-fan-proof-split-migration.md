---
section: Migration notes
---
- **Fan proof rules:** bind both successors to the same two points. `yFailToStart` becomes `yFault`
  of AHU-0040, FCU-0008 or FPB-0007; `yUnexpectedRun` becomes `yFault` of AHU-0041, FCU-0009 or
  FPB-0008. Severity 2 becomes 1 and 3. A failed start took 15 s (AHU) or 60 s (FCU, FPB), now 15 s:
  set `start_proof_time` above the slowest healthy start. A stop took 15 s (AHU) or 60 s, now 60 s.
  IDs: [registry.json](https://github.com/jscott3201/open-control-library/blob/main/registry.json)
  (#209).
