---
section: Migration notes
---
- **The eight rules that count, CHW-0002, CHW-0003, HW-0006, HW-0008, SYS-0009:** Drop frames that
  only repeat the last reading. Keep one on each sample instant and one for each reading of any input
  of the rule. With one set of frames for all rules, give each rule only its own: the instants of
  another rule only repeat a reading. For closer frames, read the value again. Do not add two frame
  intervals to the waits: the sums hold as they are (#534).
