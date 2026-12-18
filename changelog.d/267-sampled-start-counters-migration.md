---
section: Migration notes
---
- **CHW-0009, PMP-0004, RTU-0001, TOWER-0003:** Bind `yWindowValid` and report NO_EVAL while it
  is false. Stop setting `initial_running_status`, `count_scale`, `evaluation_window` (CHW-0009,
  PMP-0004), `count_window` and `alarm_delay` (RTU-0001, TOWER-0003); to retune those, ask for a
  variant ([Engine #1228](https://github.com/jscott3201/open-control-engine/issues/1228)). Frame
  at every 60 s sample instant or faster: a regular tick above 60 s, valid before up to 300 to
  600 s, now reads NO_EVAL for good. New IDs are in [registry.json](https://github.com/jscott3201/open-control-library/blob/main/registry.json) (#267).
