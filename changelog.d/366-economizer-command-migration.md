---
section: Migration notes
---
- **RTU-0004:** enter `min_oa_margin` a few points above each unit's minimum, or report NO_EVAL.
  Enter whether the minimum moves, with the point or table that gives it, or report NO_EVAL above
  `econ_relock_temp`. Enter whether the economizer stays open while a compressor runs, or report
  NO_EVAL at or below that temperature. If you do nothing, units with a minimum above 25% keep
  alarming in warm weather (#366).
