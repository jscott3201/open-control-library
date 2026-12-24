---
section: Migration notes
---
- **AHU-0022:** new ID in
  [registry.json](https://github.com/jscott3201/open-control-library/blob/main/registry.json);
  points and outputs are unchanged. Drop `long_window` and `k`, add `smoothing_window`
  (`smooth.delta`), and set `window` at `mu.delta` and `mad.delta`. Report NO_EVAL for 30 min
  instead of 2 h. Expect new alarms on units that always hunt; each clears when the hunting
  stops, so a host can follow `yFault` (#327).
