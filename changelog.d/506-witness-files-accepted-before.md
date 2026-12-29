---
section: Changed
---
- The witness lint refuses a file that nests past 128 levels or holds half of a surrogate pair, such
  as `"\ud800"`. It accepted both in a clock witness before (#506).
