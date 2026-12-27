---
section: Migration notes
---
- **CHW-0007:** Enter the lowest output of the machine from the maker's data. If it is above 20%,
  set `minimum_load` above it. Until you know it, `yFault` is NO_EVAL while `yTooCold` is true,
  and a chiller that really runs too cold is not reported. With motor current, or a part load that
  you have not checked, the whole rule is NO_EVAL until `minimum_load` lies above the highest
  value of that signal at the lowest output over all condenser water temperatures in use, and at
  least at 20% (#367).
