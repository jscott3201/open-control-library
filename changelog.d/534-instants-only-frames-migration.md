---
section: Migration notes
---
- **SYS-0010, VAV-0007, VAV-0008, VAV-0009:** Frame on the whole multiples of the sample period (60,
  60, 300 and 60 s as shipped) and nowhere else, with the last reading of every input at or before
  each. A host that framed each reading drops those in between; one whose timer is off the multiples
  moves it. With one set of frames for all rules, give these four only the frames on their instants
  (#534).
