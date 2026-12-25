---
section: Migration notes
---
- **Binding requests:** a reader of `oce/bind/v1` must require the array `host.provided` and accept the
  decision `provided` and the selection `{"provided": id}`. A host that embeds the engine writes the
  array, empty if unused, only once its engine reads it: 0.13.0 refuses it as `unknown`. See the
  [exchange](https://github.com/jscott3201/open-control-library/blob/main/docs/design/binding-exchange.md) (#345).
