---
section: Fixed
---
- The book shows the whole text of 28 table rows on 15 fault pages again. A `|` in a value, as in
  `|sat − mat|`, ended the row there, so RTU-0003 said "Maximum" and not what the threshold means.
  The cards were right. A row that does not fit its header now fails the build (#576).
