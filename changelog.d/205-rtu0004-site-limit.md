---
section: Changed
---
- **Rule behaviour:** Report NO_EVAL for RTU-0004 until the site has entered the unit's own fixed
  dry-bulb limit in `econ_lockout_temp` and that value plus 1 °C in `econ_relock_temp`. The defaults
  never count as entered: they alarm on healthy units. The rule does not apply without such a limit (#205).
