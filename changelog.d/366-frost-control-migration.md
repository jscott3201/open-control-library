---
section: Migration notes
---
- **ERV-0002:** enter the kind of frost control and the temperature at which it turns on, as
  `frost_threshold` less the sensor error, or report NO_EVAL. Unbind the rule from a control that
  reads the leaving exhaust air or a pressure drop. For a timed defrost, set `alarm_delay` above
  the longest pause. If you do nothing, such healthy units keep alarming in the cold (#366).
