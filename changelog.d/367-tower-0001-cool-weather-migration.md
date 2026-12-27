---
section: Migration notes
---
- **TOWER-0001:** Enter the lowest wet-bulb temperature at which the clean tower, with the fan at
  `fan_capacity_threshold`, design water flow and its highest load, stays below
  `approach_high_band` by at least the error of the measured approach. Take it from the tower's
  performance data or a measurement, not from the design point. Until then the verdict is NO_EVAL
  (#367).
