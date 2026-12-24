---
section: Migration notes
---
- **RTU-0007:** new output `yBaselineInvalid`, new parameter `min_baseline` and new IDs in
  [registry.json](https://github.com/jscott3201/open-control-library/blob/main/registry.json).
  Every baseline below 0.1 K now alarms once the compressor has run long enough: 0.05 K
  with no split was silent. No real fit is that small. Publish at least 0.1 K. When `yFault` and `yBaselineInvalid` are both true, fix the
  baseline, not the coil; the flag alone is no alarm. At 0.1 K and above verdicts are
  unchanged (#329).
