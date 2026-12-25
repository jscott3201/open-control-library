---
section: Fixed
---
- The cards of RTU-0001, RTU-0009 and HP-0001 and the rooftop playbook no longer send a fouled coil
  or a loaded filter to RTU-0002, which cannot see them: low airflow raises the drop it watches.
  RTU-0003 still suppresses it, now because it reads both of its sensors (#363).
