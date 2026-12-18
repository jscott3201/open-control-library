---
section: Migration notes
---
- **HP-0002, HW-0001:** Bind `yWindowValid` and report NO_EVAL while it is false, for HP-0002
  on every branch. Stop setting `count_window`, `count_scale` and `alarm_delay`; to retune a
  delay, ask for a variant ([Engine #1228](https://github.com/jscott3201/open-control-engine/issues/1228)). Frame at every 300 s sample instant or faster: a regular
  tick above 300 s, valid before up to 360 s (HW-0001) or 450 s (HP-0002), now reads NO_EVAL
  mostly, and from 325 s always. New IDs are in [registry.json](https://github.com/jscott3201/open-control-library/blob/main/registry.json) (#267).
