---
section: Migration notes
---
- **VAV-0003:** new ID in
  [registry.json](https://github.com/jscott3201/open-control-library/blob/main/registry.json); points
  and parameter paths are the same. If you bind one setpoint to both inputs, the rule now never
  alarms: bind the effective heating and cooling setpoints. If you changed `zone_deadband`, up or
  down, the band now starts that far above the heating setpoint, not below; a negative value now
  brings the old alarms back. If you set `aboveHtg.t` alone, reverse its sign to keep your edge.
  Otherwise set nothing (#324).
