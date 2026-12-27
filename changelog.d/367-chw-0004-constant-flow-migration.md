---
section: Migration notes
---
- **CHW-0004:** Enter f, the lowest flow of the loop as a share of its design flow (1 if the flow
  is constant or not known). Set `min_load_for_eval` to f × 60%, but at least 40%. Where it is
  above 40%, `chiller_load` must be the cooling output of the whole loop. If you have only the
  motor current, follow the card's Host requirements (#367).
