---
section: Migration notes
---
- **RTU-0005 and RTU-0006 give no verdict on any unit until you have entered its design fraction,
  also where 0.15 happened to be right.** Where supply airflow changes, RTU-0005 takes the highest
  healthy fraction and misses a moderate excess at full airflow; RTU-0006 takes the lowest. For
  RTU-0006, also enter whether the unit has demand ventilation, the point for its present minimum
  and the design minimum in the same unit. If you do nothing, healthy units keep alarming (#366).
