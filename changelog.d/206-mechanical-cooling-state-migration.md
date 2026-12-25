---
section: Migration notes
---
- **AHU-0029:** load the new graph ([ids](https://github.com/jscott3201/open-control-library/blob/main/registry.json)).
  A host that still sends 3 for mechanical cooling at minimum outdoor air gets silence, not an error:
  send 4, or set `mech_cooling_mode_code` (`kMech.k`) to 3. Send 3 only for economizing with
  mechanical cooling, and report NO_EVAL there. A site that set its own code keeps it. Points and
  outputs are the same (#206).
