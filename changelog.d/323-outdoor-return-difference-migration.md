---
section: Migration notes
---
- **AHU-0017, AHU-0034:** new output `yTempDeltaOk`, new parameter `delta_min` (`deltaOk.t`, 6.0 °C)
  and new IDs in
  [registry.json](https://github.com/jscott3201/open-control-library/blob/main/registry.json).
  Inputs are the same. Move a commissioned site value of your own difference gate into `delta_min`,
  then drop that gate and keep feeding samples. Report NO_EVAL while `yTempDeltaOk` is false;
  `yFault` is then false. Lower `delta_min` only above the two sensors' combined error (#323).
