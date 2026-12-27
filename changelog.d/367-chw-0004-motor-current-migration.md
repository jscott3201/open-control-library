---
section: Migration notes
---
- **CHW-0004:** Sites that have only the motor current lose their verdict until this value is
  entered. A healthy plant alarms when the current reads 1 point too high at f = 0.67, 5 at 0.6,
  11 at 0.5 and 23 at 0.3. Feed the cooling output instead. Or add the excess of the current, at a
  load of f × (50% + margin), to that load, and use the sum as `min_load_for_eval`, at least 40%.
  The card has an example (#367).
