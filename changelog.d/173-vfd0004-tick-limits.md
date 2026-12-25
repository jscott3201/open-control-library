---
section: Fixed
---
- **Rule behaviour:** Give VFD-0004 one frame every 60 s, and from faster data take one reading a
  minute, not an average. A slower tick misses fast hunting; at a few seconds sensor noise counts as
  crossings. The 14.3 s limit on the card and in the pump playbook was wrong. IDs are unchanged (#173).
