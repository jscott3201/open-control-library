---
section: Migration notes
---
- **AHU-0016, AHU-0025:** know for each unit whether it dries the air with reheat, protects its
  coils from freezing or exercises its valves, and read from the controller when it does. Do not
  infer it from the valve commands. If you do not know, report NO_EVAL. Start fresh when the state
  ends. Unbind AHU-0016 from a unit with a hot and a cold deck. If you do nothing, healthy units
  keep alarming in these states (#365).
