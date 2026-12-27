---
section: Migration notes
---
- **CHW-0002:** Check what `chiller_load` is. If it is motor current, or a part load that you have
  not checked, feed the cooling output. If you cannot, report NO_EVAL, unless the reset follows
  that signal (#367).
