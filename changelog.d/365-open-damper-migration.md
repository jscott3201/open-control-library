---
section: Migration notes
---
- **AHU-0037:** compute the difference of its two temperatures and report NO_EVAL at 6 °C or less.
  Where the minimum position moves above the rule's limit, read it from a point, or from a table
  over a named point such as fan speed, and report NO_EVAL up to 0.5% above it. With neither, or if
  you do not know whether it moves, report NO_EVAL throughout. If you do nothing, demand ventilation
  keeps alarming in hot weather (#365).
