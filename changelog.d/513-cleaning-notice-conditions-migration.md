---
section: Migration notes
---
- **HP-0002, TOWER-0003:** Hide the cleaning notice while `yWindowValid` is false, while a host gate
  is closed, and after a gap between readings that makes an alarm NO_EVAL. Elsewhere show it while its
  count condition holds, also while only a quiet result is NO_EVAL (#513).
