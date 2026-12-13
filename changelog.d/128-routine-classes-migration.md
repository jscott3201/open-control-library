---
section: Migration notes
---
- Add `oco` (`https://w3id.org/open-control/brick#`) to routine JSON-LD contexts.
  Replace `ocl:` with `oco:` for `SoftwareSignal`, `DerivedSignal`, `DerivedAggregate`
  and `DerivationFunction`. Keep profile, binding, manifest and property terms under
  `ocl:` (#128).
