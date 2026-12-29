---
section: Migration notes
---
- **FCU-0007:** Read `confidence` again; it is MEDIUM now. Do not report NO_EVAL only because no log
  of commissioning tests exists; leave out the tests that are logged. Before you order a repair, ask
  whether a test was running. The bindings stay the same (#539).
