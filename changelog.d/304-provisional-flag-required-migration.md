---
section: Migration notes
---
- Write `provisional` on every row of a point dictionary you maintain: `false`
  only for a mapping you have reviewed, `true` for any other. Readers keep
  treating a missing flag as not confirmed, because 14 sys, vav and zone rows
  omit it until their family is reviewed (#304).
