---
section: Migration notes
---
- **CHW-0007:** If the lowest output of the machine is above 20%, set `minimum_load` above it,
  also with the cooling output as the load. With motor current, or a part load that you have not
  checked, set it above the highest value that this signal shows at the lowest output over all
  condenser water temperatures in use, and at least 20%. Report NO_EVAL until you know that value
  at the warmest water (#367).
