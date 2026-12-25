---
section: Migration notes
---
- **RTU-0002:** new ID in
  [registry.json](https://github.com/jscott3201/open-control-library/blob/main/registry.json); outputs
  and parameter paths are the same. Map a measured `Mixed_Air_Temperature_Sensor` instead of return
  air. A unit without one is not judged: map neither return air nor a computed value. Measure each
  stage baseline again as mixed minus supply air, because outdoor air shifted the old ones. Below
  1.2 K a stage is now unmapped (`yStageOk` false). An alarm means low cooling capacity, not a
  fouled coil (#363).
