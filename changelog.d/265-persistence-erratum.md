---
section: Fixed
---
- Correct the event-counter design note: replay witnesses run through the engine's
  commissioning verifier, not a compared `oce replay` trace. A mutant that drops only the
  persistence term, now measured, dies at 60.5 s but not 61 s on a 60 s tick, and on a dropped
  frame or a restart (#265).
