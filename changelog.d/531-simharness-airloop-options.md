---
section: Changed
---
- The simulation harness refuses `--bias` and `--faultmodel` outside `--mode airloop`, with exit code 2.
  It ignored them there without a word (#531).
