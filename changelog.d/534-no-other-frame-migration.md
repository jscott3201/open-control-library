---
section: Migration notes
---
- **The eight rules that count, CHW-0002, CHW-0003, HW-0006, HW-0008, SYS-0009:** A host that repeated
  its last reading in frames between the readings drops them. Keep the frame on each sample instant
  and one for each reading of any input. For closer frames, read the value again. Do not add two frame
  intervals to the waits of the cards: the sums hold as they are (#534).
