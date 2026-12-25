---
section: Migration notes
---
- **Tower fan proof:** bind TOWER-0007 and TOWER-0008 to the two points of TOWER-0004.
  `yFailToStart` becomes `yFault` of TOWER-0007, `yUnexpectedRun` becomes `yFault` of TOWER-0008.
  Severity 2 becomes 1 and 3. Both directions took 120 s; a failed start now takes 15 s and a stop
  60 s. Set `start_proof_time` and `command_off_time` above the slowest healthy start and stop. IDs:
  [registry.json](https://github.com/jscott3201/open-control-library/blob/main/registry.json) (#241).
