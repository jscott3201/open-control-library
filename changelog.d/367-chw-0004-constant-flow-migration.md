---
section: Migration notes
---
- **CHW-0004:** Enter f, the lowest flow of the loop as a share of its design flow (1 if it is
  constant or not known). Set `min_load_for_eval` to f × (50% + 0.5 K / `design_delta_t`), with at
  least 60% in the brackets and at least 40% as the result. Feed `chiller_load` with the cooling
  output of the whole loop, not of the lead chiller. If you have only one chiller's load, or only
  motor current, follow the card's Host requirements (#367).
