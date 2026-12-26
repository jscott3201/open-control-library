---
section: Added
---
- `python3 tools/update_digests.py --write` brings every digest up to date after an edit and lists
  each old and new value; `--check` only reports. It stops when a content id moves that
  `--allow-content-id-change` does not name, and never freezes a moved binding answer again (#470).
