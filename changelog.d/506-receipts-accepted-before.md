---
section: Changed
---
- V-5 and the simulation harness refuse what they accepted before: a receipt over 64 MiB or past 128
  levels, a repeated key, `NaN`, `Infinity` and half of a surrogate pair. V-5 also refuses UTF-16,
  UTF-32 and a byte order mark, which it accepted (#506).
