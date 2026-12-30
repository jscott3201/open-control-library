---
section: Changed
---
- The simulation harness refuses a loop and not the whole run: it still replays each rule that reads
  only accepted loops. It ends with a report of the rules that it did not replay, with the reasons and
  their number (#531).
