---
section: Added
---
- The release gate fails a release whose `ENGINE_PIN` is not the commit of a released engine tag, and
  names the nearest tags. Between releases the pin may be any engine commit. Releases up to 0.4.1
  predate the rule: each pinned a commit with no tag (#526).
