---
section: Migration notes
---
- **RTU-0005 and RTU-0006: report NO_EVAL until you have entered the unit's design fraction, also
  where 0.15 happened to be right.** Where supply airflow changes, RTU-0005 takes the highest
  healthy fraction and misses a moderate excess at full flow; RTU-0006 the lowest, and is NO_EVAL at
  0.05 or less. For RTU-0006, enter whether it has demand ventilation, and its present and design
  minimum in one unit or a status that shows it below design. If you do nothing, healthy units keep
  alarming (#366).
