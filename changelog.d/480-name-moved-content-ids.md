---
section: Added
---
- The gate fails when a content id moves or is removed and no new `**Breaking (identity):**` entry
  names it. One entry can cover an engine pin, but a count with a link no longer does.
  `python3 tools/lint/content_id_moves.py` also lists every move since the last release (#480).
