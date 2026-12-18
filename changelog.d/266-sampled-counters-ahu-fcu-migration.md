---
section: Migration notes
---
- **AHU-0004, FCU-0001:** Bind `yWindowValid` and report NO_EVAL while it is false; on
  FCU-0001 it replaces `yWindowFull`. Stop setting `initial_state`, `initial_operating_state`,
  `count_window`, `count_scale` and `alarm_delay`. Deliver a frame at every 300 s (AHU-0004)
  or 180 s (FCU-0001) sample instant or more often. A site that retuned `alarm_delay` asks
  for a variant ([Engine #1228](https://github.com/jscott3201/open-control-engine/issues/1228)).
  New IDs are in [registry.json](https://github.com/jscott3201/open-control-library/blob/main/registry.json) (#266).
