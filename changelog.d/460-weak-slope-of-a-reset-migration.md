---
section: Migration notes
---
- **CHW-0002, HW-0006, HW-0008:** where the reset moves its setpoint on a line, enter its design
  slope and set the variation tolerance of the second signal to at least `sp_flat_tolerance` divided
  by it, never below the default. Without the slope, report NO_EVAL. That includes chilled water
  reset by the outdoor temperature (CHW-0002). If you do nothing, a healthy reset with a weak slope
  alarms. In mild weather the rule now finds a fault less often, or not at all (#460).
