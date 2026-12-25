---
section: Migration notes
---
- **VAV-0003:** new ID in
  [registry.json](https://github.com/jscott3201/open-control-library/blob/main/registry.json); points
  and parameter paths are the same. On the default `zone_deadband`, set nothing. If you raised it,
  the start of the band moves the other way: 1.0 was 1 °C below the heating setpoint and is now 1 °C
  above, so check that you still want it. If you set `aboveHtg.t` alone, reverse its sign: −0.5
  meant half a degree above and now means half a degree below (#324).
