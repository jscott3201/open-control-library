---
section: Migration notes
---
- **RTU-0007:** new output `yBaselineOk`, new parameter `min_baseline` and new IDs in
  [registry.json](https://github.com/jscott3201/open-control-library/blob/main/registry.json).
  Negative baselines, silent before for a positive split, and all those below 0.1 K now
  alarm. Bind `yBaselineOk`: false means fix the published baseline, not the coil; do not
  mask `yFault` with it. Publish at least 0.1 K. At or above it verdicts and bindings are
  unchanged (#329).
