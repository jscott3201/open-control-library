# Reading the binding evidence

Start with [AHU-0031](../../../../docs/design/binding-exchange.md#worked-baseline-ahu-0031).
This is a **pre-freeze transcription**, not producer output. `5ce3e70e` through
`a783d847` differs only in the exchange note and its changelog entry. Source
checks pin the registry (including card and CXF hashes) and the sorted
`sha256␠␠path LF` listing of 15 dictionaries and two interfaces. No annotation
or prior subject table supplies answers. One reader must still independently
trace each row before freeze. Never bless a difference by rerunning a writer.

| Baseline | Bundles | Determinate | Insufficient | Incompatible | Ambiguous | Eligible |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Verified faults | 137 | 164 | 203 | 0 | 0 | 22 |
| Reference routines | 2 | 0 | 9 | 0 | 0 | 0 |

The 203 include 162 provisional, 23 unspecified and 18 confirmed uses
without a cited quantity. Missing recipes are additional diagnostics on 50
uses, not additional inputs. The plans describe offline selection only.

## Literal notation

UTF-8, LF, space-separated; skip blank lines and lines starting with `#`.
`terms.txt` is a shared phrasebook, not read from a graph. `@` names the
defining family and equipment (`-` absent). Decimal keys are stable handles
for the 179 used definitions; mnemonic keys name interface inputs. The
columns are key, literal class (interface: connector id), selector, scale
and method handle. Expand `o:` under OCO, other classes under Brick.
`+`, `=`, `>` mark part, own and serving components; `:` marks a role.
These four include the following local word as `__` qualifier in the
boundary name. `site` and `space` are unqualified. No parsing names for
semantics. See `binding_literals.py` for all fixed spelling pairs, including
integer `int`/`count`, non-QUDT `ratio`, enum identity and routine aliases.
Root and direction follow this contract; append `.` and the input name.

**Requests.** Read `requests.txt` in card or interface order. AHU-0031
spells `key:point:location:requirement/delivery` in full. Elsewhere a
decimal key also names the synthetic instance under `urn:example:`; the
next letter is the location, the optional final letter the quantity.
`!` proposes that singleton instead of discovery. Interface handles have no
site hits. Each fault site uses the literal class and scale pair of the
chosen phrase, one type `t<point>`, domain `d<point>`, incoming
`<owner><point>` (`supply148` for owner `u` to avoid a use-ID collision)
and use `u<point>`. Uses require every stated field plus
class. `binding_requests.py` lists exact scope triples in `LOCATIONS` and
device types. `A` is unit, `O` site, `Z` space, `L` loop, `X`, `Q`, `Y`
devices; lowercase names are their nodes. `a` is unit-owned, `o` site,
`l` loop, `w` serving pump, `j` serving AHU, `z` imported space with no
equipment. `f,h,c,b,k,r,e,i,v` are unit parts. `x` is the AHU actuator.
SYS `m,n,d,t` use loop, space, device, site; `q,y,u` serve the space and
`p` is a reheat valve part. `role:scope:keys` and `pair:scope:keys` are
constraint `r` and positive ordered commissioning `yes1`. Blocked tuples
are not tested. Sources `c,g,d,z,i` are card, CXF, family dictionary,
imported zone dictionary and interface respectively, at the full base
commit. Each input cites `c,g` and its defining source.

**Quantity review.** Lowercase `t,p,d,w,v,k` gives *only delivery* of
absolute temperature, pressure, dimensionless, power, volume flow or
temperature difference; omission gives none. Uppercase supplies a separate
requirement and a same-valued synthetic delivery. The citations below are
to `description` of the specified defining record, not `s223`, the scale,
the class name or the delivered value. Check the description alongside
each card's `points` entry.

* `T` (`ThermodynamicTemperature`): air and active setpoint readings
  1,2,4,5,41,43,44,54–56,72,73,89,117,118,120,121,159,170–172,182–184;
  water stream temperatures and targets 32–34,36,90–92,152,153. These state
  temperatures at particular locations or targets, not rises or splits.
* `W` (`Power`): 28,71,115 explicitly describe electrical input power.
* `D` (`dimensionless`): 8,63,122,167 describe relative actuator travel,
  with endpoints closed and fully open. The VAV-0005 controls separately
  cite the card's relative stroke calculation; baseline 166 leaves it open.
* No generic pressure versus differential or mass versus volume choice
  from a unit. Leave 37,49,50,61,62,66,94,113,163–166 uncited. Also leave
  tentative fault quantities open. The interface explicitly names the
  seven routine Real quantities. All fault scales cite the defining row,
  routine Real scales the interface. No silent conversion.

**Private answers.** `private/answers.txt` states eligibility independently.
Full form `key:outcome:hit:proof`; shorthand `key outcome proof` concatenated
uses that key itself as the literal hit. `C,T,U` stand for the six claim
tuples in design order: present values have source/record 0/0, flag false,
true or null respectively, only C effective; absent fields have no origins.
`private/methods.txt` lists OCO function (or `-` for prose) and ordered input
classes, even empty. `private/prose.txt` is keys then exact remainder.

| Macro | Candidates / leads | Decision and selected | Reasons |
| --- | --- | --- | --- |
| `C+` | hit / – | determinate, point hit | unique(hit) |
| `C-` | hit / – | insufficient, null | missing-quantity-requirement(null) |
| `T?`, `U?` | – / hit | insufficient, null | provisional or unspecified(null) |
| `T*`, `U*` | – / hit | insufficient, null | as above plus missing-derivation(hit) |
| `U0` | – / – | insufficient, null | no-confirmed-mapping(null) |

`binding_private.py` lists the literal `PROOFS` (substitute hit for `@`,
add use, type and domain; `U0` just use). `&scope:keys` means copy the
union of those witnesses, `r`, scope and their citations to every member;
`&scope+:keys` additionally cites `yes1`. No scoring, lookup of site hits
or propagation of outcomes. The 20 real-subject site controls are separate
(`binding_sites.py`, `private/fan.txt`, `binding_private_sites.py`):
68 rows, 6 determinate, 53 insufficient, 7 incompatible, 2 ambiguous.
The strict subclass is a synthetic stipulation only; never add point edges
to the equipment index.

## Reproduce before freeze

In the gate Python environment, run `python -m unittest tools.lint.tests.test_binding_evidence`.
For inspection use `request(bundle, index_sha256)` in `binding_requests`
and separately `answer(bundle, digest(encoded(req)))` in `binding_private`
under `tools.lint.tests`. `encoded` is compact sorted-key UTF-8 JSON plus LF.
Tests use 64 zeroes in place of the unreviewed index hash only for local
transcription locks. Never send that stand-in. Permutations compare the
same result, not the request digest.

Run `python -m tools.lint.tests.binding_index target/ontology/Brick.ttl PATH_TO_UPSTREAM_JSON`
with `pins/upstream.json` from OCO `3fcde558`, redirecting stdout to scratch.
Both inputs and the tracked extension are checked before parsing. Compare
442 explicit edges and exact bytes against an independent extraction before
reviewing the separate digest. No synthetic cycle belongs in these bytes.
Producer key reconciliation (`required_inputs`, `oce doc --json`), native
boundary and counter tests, cyclic traversal, CLI refusals and actual result
comparison require Engine or a separately qualified pin. No producer runs
in this fixture check.
