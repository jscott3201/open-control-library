---
section: Migration notes
---
- **RTU-0002:** new ID in
  [registry.json](https://github.com/jscott3201/open-control-library/blob/main/registry.json); outputs
  and parameter paths are the same, one input changed. Map `Mixed_Air_Temperature_Sensor` instead of
  return air. Measure each stored stage baseline again as mixed minus supply air: the old ones are
  return minus supply, which outdoor air shifts. A baseline below 1.2 K now leaves its stage unmapped
  (`yStageOk` false). An alarm means low cooling capacity, not a fouled coil (#363).
