---
section: Added
---
- `python3 tools/book/generate.py --site` writes the documentation as plain Markdown pages and
  one list, in the form that the common documentation site takes. The book does not change, but
  its generator now refuses a source that is a symbolic link or cannot be read, and stops after
  60 seconds (#563).
