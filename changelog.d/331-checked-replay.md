---
section: Added
---
- The gate replays every scenario of every fault rule in Checked execution, the default on a host,
  and fails on a refused frame. `oce verify` replays in Reference execution, so a rule that divides
  by zero could pass it (#331).
