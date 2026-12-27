---
section: Changed
---
- **Rule behaviour:** VFD-0005 suppresses VFD-0002, VFD-0003 and VFD-0004 only while it is active.
  In an approved bypass it is NO_EVAL, so the host reports NO_EVAL for them itself, as for
  VFD-0001. After a suppression and after every other gate they start fresh (#367).
