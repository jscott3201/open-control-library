# VFD Fault Rules

Variable frequency drive fault detection rules (`VFD-*`). Source
grounding: HVAC FDD Reference v1.0 ch.15, PNNL VFD O&amp;M guidance, NIST's
generic faulty-regulation work, and verified library hunting precedents (see
each card's Deviations section). Application-agnostic: the same five rules serve
fan, pump, and other process drives, with the process-variable pair bound per
application.

Point dictionary: [`points/vfd.points.json`](../../points/vfd.points.json).

## Index

| ID | Name | Sev | Method | Status |
|---|---|---|---|---|
| VFD-0001 | Command vs feedback deviation | 2 | rule | **verified** |
| VFD-0002 | At minimum speed with load unsatisfied | 3 | rule | **verified** |
| VFD-0003 | At maximum speed with load unsatisfied | 3 | rule | **verified** |
| VFD-0004 | VFD process-loop hunting | 3 | rule | **verified** |
| VFD-0005 | VFD not in remote automatic control | 2 | rule | **verified** |

VFD-0001/0002 severity and method follow the reference's ch.15 cards. The three
library-authored expansion rules classify their adopted thresholds and source
adaptations on-card.

## Relationships

- All five rules share the `vfd-pump-faults` playbook.
- VFD-0001 suppresses the speed-limit and hunting rules when speed feedback is
  not trustworthy. VFD-0005 suppresses those rules and VFD-0001 on the same drive
  while VFD-0005 is active, because the drive then does not follow its remote
  command. In an approved bypass VFD-0005 is NO_EVAL and suppresses nothing:
  there the host reports NO_EVAL for the four rules itself, as their preconditions
  say. After either, they start fresh.
- VFD-0002 where its loop is short is a control fault. An obstruction or an
  undersized machine drives a working loop to maximum speed, which is VFD-0003. A
  current or torque limit, or a maximum set in the drive, holds the speed below
  the command. More than 5 points below (the default), that is VFD-0001. A maximum
  in the drive that is closer is entered as `max_speed` of VFD-0003.
- No drive-control cluster is declared: mode, tracking, capacity, and tuning
  findings are peer symptoms without one causal trigger whose correction should
  clear the rest.
