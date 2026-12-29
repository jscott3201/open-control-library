---
section: Fixed
---
- V-5 and W-9 refuse a receipt whose count is `false` or `0.0`, which they took as 0. A count is an
  integer from 0 to 2^64 - 1 (#506).
