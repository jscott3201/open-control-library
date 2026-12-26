---
section: Migration notes
---
- **RTU-0011:** keep feeding this rule the real readings while the compressor is off, and report
  NO_EVAL in that time. The delay starts again with each run, and only a run that is judged for
  longer than the delay clears an alarm. If you stop feeding and go on with the same state, the
  pause counts: 10 minutes on and 10 off alarm after 20 minutes (#459).
