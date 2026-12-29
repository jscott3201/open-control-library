---
section: Migration notes
---
- **AHU-0004, FCU-0001:** Clean the mode by the rule on the card, not by a debounce, and show the count.
  Deliver each reading the set time (30 s) late, in a frame with the reading's own time; frames for the
  clock condition follow that time line. A dropout is sure to go if its length plus twice the longest
  gap between readings is at most the set time. Nothing goes where every gap is longer than half of it
  (15 s), and an alarm can be flicker. Between the two, some or all go (#500).
