---
section: Migration notes
---
- **CHW-0002, CHW-0007:** Check what `chiller_load` is. If it is motor current, or a part load
  that you have not checked: feed the cooling output. If you cannot, report NO_EVAL for CHW-0002,
  unless the reset follows that signal. For CHW-0007 set `minimum_load` above the highest value
  that the signal shows while the machine runs at its lowest output, and at least 20%. Report
  NO_EVAL until then (#367).
