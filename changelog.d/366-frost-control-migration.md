---
section: Migration notes
---
- **ERV-0002 gives no verdict on any unit until you have entered the kind of frost control and the
  temperature at which it turns on, also where -10 °C happened to be right.** Enter that
  temperature less the sensor error as `frost_threshold`. Unbind the rule from a control that
  reads the leaving exhaust air or a pressure drop. For a timed defrost, set `alarm_delay` above
  the longest pause. If you do nothing, healthy units keep alarming in the cold (#366).
