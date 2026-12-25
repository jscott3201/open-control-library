---
section: Migration notes
---
- **AHU-0019, AHU-0035:** count a zone as reheating above a 10% command, over all served zones that
  report, boxes without a reheat coil included. Electric heaters count by their command, staged ones
  while any stage is on. If you do nothing, a count above 5% makes AHU-0019 alarm more easily and
  AHU-0035 less, one above 50% the reverse (#364).
