# RTU Fault Rules

Packaged rooftop unit fault detection rules (`RTU-*`). Source grounding:
HVAC FDD Reference v1.0 ch.11 (adapted authority — see each card's Deviations
section). For scale only: Cowan's 2004 survey of packaged RTU economizers found
at least one economizer fault on 54% of the units surveyed — an RTU study
population, not a rate for any other equipment population, and not a finding
rate for any single rule below. No prevalence ranking among RTU faults is
claimed.

Point dictionary: [`points/rtu.points.json`](../../points/rtu.points.json).

## Index

| ID | Name | Sev | Method | Status |
|---|---|---|---|---|
| RTU-0001 | Compressor short-cycling | 2 | rule | **verified** |
| RTU-0002 | Low cooling capacity | 3 | statistical | **verified** |
| RTU-0003 | SAT/MAT inconsistency (AFDD0) | 3 | rule | **verified** |
| RTU-0004 | Economizer not modulating | 3 | rule | **verified** |
| RTU-0005 | Excess outdoor air | 3 | rule | **verified** |
| RTU-0006 | Insufficient ventilation | 2 | rule | **verified** |
| RTU-0007 | Condenser airflow restriction | 3 | statistical | **verified** |
| RTU-0008 | Refrigerant undercharge — superheat/subcooling divergence | 3 | rule | **verified** |
| RTU-0009 | Refrigerant overcharge — high liquid subcooling | 3 | rule | **verified** |
| RTU-0010 | RTU supply-fan proof-of-operation failure | 2 | rule | **verified** |
| RTU-0011 | RTU supply-air temperature tracking failure | 3 | rule | **verified** |

RTU-0001..007 follow the reference's ch.11 cards (its §5.8.3 index carries
no severity column). RTU-0008 and RTU-0009 are library-authored charge rules;
RTU-0010 is a severity-2 proof-of-operation adaptation and RTU-0011 a tracking
adaptation.
RTU-0007 shipped once the host-fitted-baseline
convention resolved its two-variable (stage AND outdoor temperature) curve
as the derived point `cond_split_baseline`; its remaining constraint is the
condenser leaving-air temperature sensor, which is not assumed present on a packaged unit, declared
on the card as a retrofit gate rather than a deferral.

## Relationships

- **RTU-0001** counts compressor starts. A quiet result needs readings no
  further apart than the compressor's shortest time on or off, and an alarm needs
  readings without a pause longer than the alarm delay (see the card).
- **RTU-0003 is PNNL's AFDD0**, the supply and mixed air consistency check. While
  active it suppresses RTU-0002, which reads the same two sensors (declared in its
  frontmatter). It does not suppress RTU-0004, which reads neither temperature.
- **RTU-0005/RTU-0006** are the excess/deficit halves of the outdoor-air-fraction
  measurement; the reference gates both behind the AHU-0028 mixing-box
  envelope check, instantiated against the RTU's own mat/oat/rat points (the
  062 graph is equipment-agnostic).
- **RTU-0004** is a CLU-03 member (economizer failure, trigger AHU-0017's
  cluster) and shares the economizer-failure playbook. No rule in this family
  checks the outdoor air sensor it reads.
- **RTU-0010** compares the final supply-fan command with independent proof.
  Read its direction before RTU-0001..006 and RTU-0008/0009: fail-to-start
  contests their running/airflow premise or evidence quality, while unexpected
  operation does not make their physical evidence invalid by itself.
- **RTU-0011** compares discharge temperature with the final active mode-specific
  target while fan and mechanical delivery are proven. Its warm/cold direction
  leads investigation across capacity, airflow, economizer, refrigerant, and
  control findings; proof rules remain related rather than unconditional suppressors.
