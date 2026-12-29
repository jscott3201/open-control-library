---
section: Added
---
- The fault lint checks `confidence` and `estimation_method` against the lists in `SCHEMA.md`. It
  refuses an `emissions.method` that is not one name in capitals, and `DIRECT_EMISSIONS` on a card
  without `DIRECT_MEASUREMENT` (#515).
