---
section: Migration notes
---
- **CHW-0001:** compute the load as cooling output over rated tons and fit all four coefficients
  again; without such a load report NO_EVAL. The condenser water point is the water that leaves the
  condenser: a host that feeds the colder water from the tower must change the point before the new
  fit. If you do nothing, a load from motor current keeps hiding a worn chiller (#364).
