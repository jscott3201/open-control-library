---
section: Migration notes
---
- **AHU-0022:** new ID in
  [registry.json](https://github.com/jscott3201/open-control-library/blob/main/registry.json).
  Drop `long_window` and `k`, add `smoothing_window` (`smooth.delta`), and set `window` at
  `mu.delta`, `mad.delta` and `drift.delta`. Send a frame every 30 s or faster (60 s supported).
  While the rule may not judge, drop its state. Report NO_EVAL for 62 min after every fresh start
  (`smoothing_window` + 2 × `window` + `alarm_delay`). Expect new alarms on units that always
  hunt (#327).
