---
section: Migration notes
---
- **AHU-0029:** load the new graph ([ids](https://github.com/jscott3201/open-control-library/blob/main/registry.json)).
  A host that still sends 3 for mechanical cooling at minimum outdoor air gets silence, not an error:
  send 4, or set `kMech.k` to 3 and never send 3 for economizing with mechanical cooling. A host
  already sending 4 is newly judged there: first set `dmprEcon.t` above each unit's minimum damper.
  Report NO_EVAL for economizing with mechanical cooling. A code you set stays. Points and outputs
  are the same (#206).
