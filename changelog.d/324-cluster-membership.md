---
section: Changed
---
- VAV-0003 leaves cluster CLU-05, and `clusters` on its card is empty. An oversized minimum airflow or
  too cold supply air no longer causes its alarm, so do not expect it to clear, or hide it, behind
  VAV-0006. It keeps the `vav-min-flow-reheat` playbook (#324).
