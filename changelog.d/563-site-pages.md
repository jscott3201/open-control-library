---
section: Added
---
- `python3 tools/book/generate.py --site` writes the documentation as plain Markdown pages for the
  common documentation site. The book stays the same. Its generator now refuses linked or unreadable
  sources, stops after 60 seconds, and refuses a second run at the same time (#563).
