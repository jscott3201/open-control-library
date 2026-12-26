---
section: Migration notes
---
- **AHU-0037:** unbind it unless the unit changes over on the difference of dry-bulb temperatures.
  Report NO_EVAL while that is 2 °C or less, or up to the sum of sensor errors and controller
  deadband if more. If the minimum position moves above the rule's limit, read it from a point or a
  table, cap a point with the highest design minimum if known, and report NO_EVAL up to 0.5% above.
  Without these facts report NO_EVAL. If you do nothing, demand ventilation keeps alarming (#365,
  #446).
