---
section: Migration notes
---
- **CHW-0009, PMP-0004, RTU-0001, TOWER-0003:** Bind `yWindowValid` and report NO_EVAL while it
  is false. Stop setting `initial_running_status`, `count_scale`, `evaluation_window` (CHW-0009,
  PMP-0004), `count_window` and `alarm_delay` (RTU-0001, TOWER-0003). Deliver a frame at every
  60 s sample instant or more often. A site that retuned the window or `alarm_delay` asks for a
  variant ([Engine #1228](https://github.com/jscott3201/open-control-engine/issues/1228)). New
  IDs are in [registry.json](https://github.com/jscott3201/open-control-library/blob/main/registry.json) (#267).
