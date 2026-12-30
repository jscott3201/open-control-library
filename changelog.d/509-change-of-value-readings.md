---
section: Changed
---
- **Rule behaviour:** On the eight rules that count, a value sent only on a change counts as read until
  the next notification, while the host confirms it by re-reads no further apart than the limit on
  gaps that the verdict needs. A re-read that differs marks a gap (but see #533) (#509).
