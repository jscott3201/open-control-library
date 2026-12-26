---
section: Migration notes
---
- **All fault rules:** a host that goes on from a saved engine state restores with it everything
  that it measures itself for the rule (hold times, run clocks, waits and earlier readings), saved
  at the same moment. If any of it is missing, comes from another moment, or the interruption was
  longer than the rule's limit for a gap, the host starts the rule fresh. If you do nothing, a
  healthy unit can alarm after a restart (#392).
