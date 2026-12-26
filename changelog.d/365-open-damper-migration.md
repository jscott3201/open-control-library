---
section: Migration notes
---
- **AHU-0037:** enter what the unit changes over on and unbind the rule unless it is the difference
  of dry-bulb temperatures. Compute that difference and report NO_EVAL at 6 °C or less, or at the
  site's `delta_min`. Where the minimum position moves above the rule's limit, read it from a point
  or a table and report NO_EVAL up to 0.5% above it. If a fact is missing, report NO_EVAL
  throughout. If you do nothing, demand ventilation keeps alarming in hot weather (#365).
