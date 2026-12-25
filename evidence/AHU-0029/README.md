# AHU-0029 with a site's own mode code

The bundle receipt covers the shipped code **4** only, because a bundle's vectors
carry no parameters (`SCHEMA.md`, T-3). `site-mode-codes.json` replays the shipped
graph with `kMech.k` set to a site's own code. 12 is a deliberately distinct test
value, not a recommended setting. The record is replayed by hand: no gate runs it,
and it does not contribute to the bundle stamp.

From the repository root, using the `oce` installed by the pinned gate:

```sh
bash .github/scripts/pinned-sources.sh check
target/gate/oce-tools/bin/oce verify evidence/AHU-0029/site-mode-codes.json \
    --subject faults/ahu/AHU-0029/graph.cxf.jsonld
```

All 4 scenarios pass and the command exits 0. Each has the OA damper at 40%, above
the 30% limit, and the cooling valve at 60%.

| `kMech.k` | `expected_mode` | `yFault` |
|---|---|---|
| 12 | 12 | Alarm at 1800 s |
| 12 | 4 | Silent: the site's code replaces the default |
| 3 | 3 | Alarm at 1800 s |
| 4, the default | 3 | Silent: no code matches |

A site that sets `kMech.k` to 3 must never send 3 for economizing together with
mechanical cooling. The rule would then alarm on a healthy unit whose damper is
fully open.
