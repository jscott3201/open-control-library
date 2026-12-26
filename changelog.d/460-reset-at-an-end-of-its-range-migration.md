---
section: Migration notes
---
- **CHW-0002, CHW-0003, HW-0006, HW-0008:** feed these rules through each stop with the last settled
  values, and judge only after the days of running that the card asks for. Enter the design limits
  of the reset and what it follows. Until then the verdict is NO_EVAL, and near the limits as the
  card says. On CHW-0003, set `high_valve_threshold` no higher than where the reset stops
  lowering, or where a coil withdraws its request. If you do nothing, a healthy reset can alarm
  (#459, #460).
