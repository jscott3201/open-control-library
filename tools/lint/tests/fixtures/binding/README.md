# Reading the binding evidence

Start with [AHU-0031](../../../../../docs/design/binding-exchange.md#worked-baseline-ahu-0031).
This is **frozen Library evidence**, not producer output. `5ce3e70e` through
`a783d847` differs only in the exchange note and its changelog entry. Source
checks pin the registry (including card and CXF hashes) and the sorted
`sha256␠␠path LF` listing of 15 dictionaries and two interfaces. No annotation
or prior subject table supplies answers. Two reviewers cleared the independently
authored decisions at `376f320` before the index and envelope freeze. A bundle
change that an issue calls for, and that leaves every answer body
byte-identical, re-pins by the steps under [Re-pins](#re-pins). A mapping
review that moves an answer body on purpose re-freezes it by hand, under an
independent clearance ([Re-freezes](#re-freezes)). Never bless any other
difference by rerunning a writer.

| Baseline | Bundles | Determinate | Insufficient | Incompatible | Ambiguous | Eligible |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Verified faults | 137 | 194 | 173 | 0 | 0 | 41 |
| Reference routines | 2 | 0 | 9 | 0 | 0 | 0 |

The 173 include 136 provisional, 19 unspecified and 18 confirmed uses
without a cited quantity. Missing recipes are additional diagnostics on 49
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

**Quantity review.** Lowercase `t,p,d,w,v,k,x` gives *only delivery* of
absolute temperature, pressure, dimensionless, power, volume flow,
temperature difference or pressure difference; omission gives none.
Uppercase supplies a separate requirement and a same-valued synthetic
delivery. The citations below are to `description` of the specified defining
record, not `s223`, the scale, the class name or the delivered value. Check
the description alongside each card's `points` entry.

* `T` (`ThermodynamicTemperature`): air and active setpoint readings
  1–5,41,43,44,54–56,72,73,89,117,118,120,121,159,170–172,182–184;
  water stream temperatures and targets 32–34,36,90–92,152,153. These state
  temperatures at particular locations or targets, not rises or splits.
* `W` (`Power`): 28,71,115 explicitly describe electrical input power.
* `X` (`PressureDifference`): 11 and 12 describe the duct static pressure and
  its setpoint as a difference from the atmospheric pressure around the duct.
  Their synthetic delivery is a `PressureDifference` too. A `Pressure`
  delivery would be `wrong-quantity`.
* `D` (`dimensionless`): 6–8,63,122,167 describe relative actuator travel,
  with endpoints closed and fully open. Baseline 166 leaves quantity open:
  VAV-0005's oscillation amplitude does not define the travel reference.
  Only `zone-damper` and `fan-damper` add `stroke`. Unlike the Library
  base sources, it resolves at `jscott3201/open-control-ontology` v0.1.0,
  [third_party/Brick.ttl](https://github.com/jscott3201/open-control-ontology/blob/3fcde558b71e05a68a8fc29bbb829bd22198f3da/third_party/Brick.ttl#L13287-L13292).
  The separately authored [commissioning requirement](damper-commissioning.txt)
  explicitly chooses dimensionless opening relative to fully open, citing
  Brick 1.5.0 `Damper_Position_Sensor`'s `skos:definition`. The scale
  citation stays `d` and delivery is unchanged. `ontology-pins.json`
  pins the Ontology commit, its upstream manifest and the Brick digest.
  Tests verify the cached Brick bytes, cited definition and separate local
  commissioning text digest. Neither the site nor a point name supplies
  this requirement.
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
or propagation of outcomes. The 22 real-subject site controls are separate
(`binding_sites.py`, `private/fan.txt`, `binding_private_sites.py`):
74 rows, 39 determinate, 26 insufficient, 7 incompatible, 2 ambiguous,
2 eligible plans. `feeds-loop` witnesses HW pump service by `wl` alone;
`opposed-feeds` retains both `wl` and the contradicting `servw`.
The strict subclass is a synthetic stipulation only; never add point edges
to the equipment index.

## Detached synthetic subjects

The other **88 controls** (115 input decisions: 27 determinate, 41
insufficient, 47 incompatible, 0 ambiguous; 20 eligible plans) are
independent synthetic contracts, not alterations to registered subjects.
They specifically need mappings, bounds, claims or native types absent
from the real corpus. `binding_synthetic.synthetic(case)` gives a detached
subject reference and request fields. It deliberately has no CXF bytes,
hash or invented source commit. `binding_private_synthetic.synthetic_result(case)`
expands only the separately written answer. At qualification Engine must
supply a faithful synthetic subject or exercise the declaration seam
privately. Check the declaration and raw hash independently, never substitute
the registered graph or send these fragments as completed requests.

* `subjects.txt`: key, native kind (Enum includes class), min, max, graph
  quantity, graph unit, ordered records. `-` is absent. `opaque` is
  `OCL-Output,1,text/plain,"synthetic"`; `C`, `T`, `U` are OCE-Point version
  1 JSON, flag false, true or absent respectively. `mixed-tentative` keeps
  both tentative origins and both gap reasons. `declarations.txt` gives binding fields
  in order: key, exact class, equipment, selector, scale, derivation. Same
  spelling rules as above. Comma lists start with OCO function or `:prose`
  and continue with ordered input classes. `commissioning.txt` supplies
  exact computation and role text (`process-role` for process), and
  independent engineering, branch and population policy by model.
* `models.txt`: template followed by `point:subject:location:delivery:fields`.
  `requirements.txt` independently states each subject's required quantity,
  scale, QUDT unit, enum, quantity citation and scale citation. `deliveries.txt`
  specifies each site channel's native domain and four engineering slots;
  neither table fills gaps in the other. `bounded` is Real [0,400], `real`
  has no bounds, `integer` is [0,2147483647], `codes` and `native` are
  Integer and native Enum Mode respectively with bounds 1–6. `mode` in the
  enum slot denotes the interface tuple, not the native class.
  `cesuqd` means class, equipment, selector, sourceUnit, unit and derivation.
  `role` and `pair` cite their constraint scope. `joint` supplies three
  binary tables on six points: equality, equality and inequality. The
  ordered truth tables are literal; no search runs. `maximum`, `lookup`
  and `daily` identify the commissioned recipes. For the two shared-class
  pairs (fan proof and software signals), propose the two intended points
  explicitly. `joint` proposes two per use. `distinct` proposes individual
  run proofs, then reuses `x` for both inputs in its negative control; the
  constraint checks IRIs directly without pairings. Other uses discover unless
  the control names an empty proposal.
* `synthetic.txt` names the scenario and model followed by request edits
  (or `-`). Reset each time. `binding_synthetic.py` spells out each edit,
  including the exact fact IDs. No scenario depends on the previous one.
  `fixture` means this synthetic contract (`commissioning.txt` for use and
  commissioning evidence), `g` the corresponding future Engine subject.
  `temp` and `difference` cite `g` for both graph slots except the explicit
  citation mutations and `no-graph-slots`, which cites `fixture`. The latter
  uses the same independently specified absolute temperature even with both
  slots absent. The hydronic drop and absolute readings are both in K but
  require different quantities. `omitted-first` removes both quantity and
  citation; `uncited-first` removes just the citation. The mixed maximum
  with a quantity gap retains the recipe's witnesses when present and
  reports missing derivation alongside the gap when absent.
* `private/synthetic.txt`: scenario, model, eligible, explicit witness
  phrase, then `point:claim:outcome:reasons[:hit]` (an explicit hit overrides
  the point shorthand for the second `reused-proof` input). The claim handle names a
  literal in `binding_private_synthetic.py` or a C-form phrasebook entry.
  `P` selects the point, `Dname` the named recipe; `I` insufficient and
  `R` incompatible retain the singleton candidate. `E` is empty search
  and `L` a singleton lead; both insufficient. `J` rejects the two
  candidates (point and point2). Reasons target null except `unique` and
  those marked `@` (each stated point); `-` is no local reason. Witness
  phrases are exact ID lists with optional `-id` or `+id` edits. All rows
  cite `fixture,g`. Constraint groups share the entire witness list.
  A missing local service or recipe in a component that actually tests a
  tuple is different from a blocked component: partners get no invented
  local diagnostic. A rejected local choice cannot contribute a tested
  pairing. The conflict and dissent examples count opaque record zero.
  In `space`, `tn` types the anchor/server only, so is not a witness.
  Independent member type facts `ta,tb` declare the aggregate population
  even without ownership links. They are not selected source type facts.
  In `other-population` the [witness rule](../../../../../docs/design/binding-exchange.md#witnesses)
  includes use scopes `A,L`, linked `recipe` and `pop`. `pop` names `B`
  instead of `recipe`'s `L`, establishing the mismatch by scope ID. `B`
  itself is neither a use nor a constraint scope; the rule does not call
  for following every population reference transitively.
  `part-source` and `outside-source` both place pressure on `coil` (ownership
  ID `np`); only the former cites the explicit `nc` part edge.

The root is `urn:open-control-library:bundle:syn_<model>` with `.x`, `.y`,
`.z`, `.s` or `.t` appended for each input. Use `SYN-<uppercase model>` as
the synthetic bundle ID. These are not registry entries. Synthetic method
selection never computes a signal. No implicit substitution of a proxy
after loss of pressure, inference of feedback absence or dropping of a
missing population member is allowed.

The two control sets total **110 scenarios, 189 decisions** (66 determinate,
67 insufficient, 54 incompatible, 2 ambiguous; 22 eligible plans).
`binding_references.py` checks every request for dangling input, source,
scope, site and host references. Instance endpoints, scope nodes and recipe
outputs declare site nodes; a type object's class IRI does not.

## Re-pins

A bundle or dictionary change that an issue calls for moves the requests
that cite it. Re-pin in four steps, and record them in the table below. The
table is a log in merge order: a bundle may have several rows, and for each
bundle and source the last row that names it wins.

1. Measure an export of the base commit and the branch with
   `python3 tools/lint/tests/binding_locks.py BASE_ROOT BRANCH_ROOT`. On the
   base it must reproduce every committed lock.
2. Show all 161 answer bodies byte-identical. A change that moves an answer
   is not a re-pin; it needs a new decision on its issue. The answer bodies
   never read bundle bytes, so this step shows only that no answer was
   edited. The evidence that the Engine's behaviour is unchanged is CI's
   comparison with the pinned `oce bind` (`binding_qualification.py`).
3. Cite each changed source at a branch commit that holds its bytes, in
   `REPINS` (`binding_literals.py`), and add one row per bundle to the end of
   the table below; `test_binding_repins.py` checks that the folded table,
   `REPINS` and the built requests agree. When a dictionary and the records
   derived from it change in several commits, the last of them holds both. The
   request format needs a 40-hex commit, the squash commit is unknown before
   the merge, and GitHub keeps the branch commit under the pull request's head
   ref. Every other source keeps `5ce3e70e`.
4. In the same change, update every lock that moved: the two aggregates
   below, also in `binding_sites.py` and `binding_private_sites.py`; the
   baseline request and `registry.json` digests in `test_binding_evidence.py`;
   and, because this file changes, the fixture listing digest in
   `binding_qualification.py` and the exchange note.

| Issue | Pull request | Bundle | Requests | Sources | Cited commit |
| --- | --- | --- | --- | --- | --- |
| [#266](https://github.com/jscott3201/open-control-library/issues/266) | [#278](https://github.com/jscott3201/open-control-library/pull/278) | `AHU-0004` | `base` | `c`, `g` | `76388feb95e213005d476829350813192dd75409` |
| [#266](https://github.com/jscott3201/open-control-library/issues/266) | [#278](https://github.com/jscott3201/open-control-library/pull/278) | `FCU-0001` | `base` | `c`, `g` | `76388feb95e213005d476829350813192dd75409` |
| [#267](https://github.com/jscott3201/open-control-library/issues/267) | [#280](https://github.com/jscott3201/open-control-library/pull/280) | `CHW-0009` | `base` | `c`, `g` | `99ab4bdcfe430db12e1f2b9d182c682185538d3b` |
| [#267](https://github.com/jscott3201/open-control-library/issues/267) | [#280](https://github.com/jscott3201/open-control-library/pull/280) | `PMP-0004` | `base` | `c`, `g` | `99ab4bdcfe430db12e1f2b9d182c682185538d3b` |
| [#267](https://github.com/jscott3201/open-control-library/issues/267) | [#280](https://github.com/jscott3201/open-control-library/pull/280) | `RTU-0001` | `base` | `c`, `g` | `99ab4bdcfe430db12e1f2b9d182c682185538d3b` |
| [#267](https://github.com/jscott3201/open-control-library/issues/267) | [#280](https://github.com/jscott3201/open-control-library/pull/280) | `TOWER-0003` | `base` | `c`, `g` | `99ab4bdcfe430db12e1f2b9d182c682185538d3b` |
| [#267](https://github.com/jscott3201/open-control-library/issues/267) | [#281](https://github.com/jscott3201/open-control-library/pull/281) | `HP-0002` | `base` | `c`, `g` | `6ea84444183e02b1b1ed48d5a6ecf948d5e4715f` |
| [#267](https://github.com/jscott3201/open-control-library/issues/267) | [#281](https://github.com/jscott3201/open-control-library/pull/281) | `HW-0001` | `base` | `c`, `g` | `6ea84444183e02b1b1ed48d5a6ecf948d5e4715f` |
| [#267](https://github.com/jscott3201/open-control-library/issues/267) | [#281](https://github.com/jscott3201/open-control-library/pull/281) | `HW-0012` | `base` | `c` | `6ea84444183e02b1b1ed48d5a6ecf948d5e4715f` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0001` | `base` | `d` | `7675f7ae5d6072d3b0a203af307d9515f032d57a` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0002` | `base` | `d`, `g` | `7675f7ae5d6072d3b0a203af307d9515f032d57a` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0003` | `base` | `d`, `g` | `7675f7ae5d6072d3b0a203af307d9515f032d57a` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0004` | `base` | `d`, `g` | `7675f7ae5d6072d3b0a203af307d9515f032d57a` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0005` | `base` | `d`, `g` | `7675f7ae5d6072d3b0a203af307d9515f032d57a` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0006` | `base` | `d`, `g` | `7675f7ae5d6072d3b0a203af307d9515f032d57a` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0007` | `base` | `d`, `g` | `7675f7ae5d6072d3b0a203af307d9515f032d57a` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0008` | `base` | `d`, `g` | `7675f7ae5d6072d3b0a203af307d9515f032d57a` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0009` | `base` | `d` | `7675f7ae5d6072d3b0a203af307d9515f032d57a` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0010` | `base` | `d`, `g` | `7675f7ae5d6072d3b0a203af307d9515f032d57a` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0011` | `base` | `d` | `7675f7ae5d6072d3b0a203af307d9515f032d57a` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0012` | `base` | `d`, `g` | `7675f7ae5d6072d3b0a203af307d9515f032d57a` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0013` | `base` | `d`, `g` | `7675f7ae5d6072d3b0a203af307d9515f032d57a` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0014` | `base` | `d`, `g` | `7675f7ae5d6072d3b0a203af307d9515f032d57a` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0015` | `base` | `d`, `g` | `7675f7ae5d6072d3b0a203af307d9515f032d57a` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0016` | `base` | `d`, `g` | `7675f7ae5d6072d3b0a203af307d9515f032d57a` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0017` | `base` | `d`, `g` | `7675f7ae5d6072d3b0a203af307d9515f032d57a` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0018` | `base` | `d` | `7675f7ae5d6072d3b0a203af307d9515f032d57a` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0019` | `base` | `d` | `7675f7ae5d6072d3b0a203af307d9515f032d57a` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0020` | `base` | `d` | `7675f7ae5d6072d3b0a203af307d9515f032d57a` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0021` | `base` | `d`, `g` | `7675f7ae5d6072d3b0a203af307d9515f032d57a` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0022` | `base` | `d` | `7675f7ae5d6072d3b0a203af307d9515f032d57a` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0023` | `base` | `d` | `7675f7ae5d6072d3b0a203af307d9515f032d57a` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0024` | `base` | `d` | `7675f7ae5d6072d3b0a203af307d9515f032d57a` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0025` | `base` | `d`, `g` | `7675f7ae5d6072d3b0a203af307d9515f032d57a` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0026` | `base` | `d` | `7675f7ae5d6072d3b0a203af307d9515f032d57a` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0027` | `base` | `d` | `7675f7ae5d6072d3b0a203af307d9515f032d57a` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0028` | `base` | `d`, `g` | `7675f7ae5d6072d3b0a203af307d9515f032d57a` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0029` | `base` | `d`, `g` | `7675f7ae5d6072d3b0a203af307d9515f032d57a` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0030` | `base` | `d`, `g` | `7675f7ae5d6072d3b0a203af307d9515f032d57a` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0031` | `base`, `conflict`, `empty-proposal`, `foreign`, `missing-domain`, `omit`, `part`, `real`, `sub-discover`, `sub-propose`, `tie`, `tie-unknown`, `unknown-rival`, `wrong-discover`, `wrong-propose` | `d` | `7675f7ae5d6072d3b0a203af307d9515f032d57a` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0032` | `base` | `d` | `7675f7ae5d6072d3b0a203af307d9515f032d57a` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0033` | `base` | `d` | `7675f7ae5d6072d3b0a203af307d9515f032d57a` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0034` | `base` | `d`, `g` | `7675f7ae5d6072d3b0a203af307d9515f032d57a` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0035` | `base` | `d`, `g` | `7675f7ae5d6072d3b0a203af307d9515f032d57a` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0036` | `base` | `d`, `g` | `7675f7ae5d6072d3b0a203af307d9515f032d57a` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0037` | `base` | `d` | `7675f7ae5d6072d3b0a203af307d9515f032d57a` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0038` | `base` | `d`, `g` | `7675f7ae5d6072d3b0a203af307d9515f032d57a` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0039` | `base`, `denied`, `uncommissioned` | `d` | `7675f7ae5d6072d3b0a203af307d9515f032d57a` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0001` | `base` | `d`, `g` | `7b904a02ebaa810b565c85d7f98e0f8940fd9360` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0002` | `base` | `d` | `7b904a02ebaa810b565c85d7f98e0f8940fd9360` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0003` | `base` | `d` | `7b904a02ebaa810b565c85d7f98e0f8940fd9360` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0004` | `base` | `d` | `7b904a02ebaa810b565c85d7f98e0f8940fd9360` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0005` | `base` | `d` | `7b904a02ebaa810b565c85d7f98e0f8940fd9360` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0006` | `base` | `d` | `7b904a02ebaa810b565c85d7f98e0f8940fd9360` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0007` | `base` | `d` | `7b904a02ebaa810b565c85d7f98e0f8940fd9360` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0008` | `base` | `d` | `7b904a02ebaa810b565c85d7f98e0f8940fd9360` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0009` | `base` | `d` | `7b904a02ebaa810b565c85d7f98e0f8940fd9360` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0010` | `base` | `d` | `7b904a02ebaa810b565c85d7f98e0f8940fd9360` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0011` | `base` | `d` | `7b904a02ebaa810b565c85d7f98e0f8940fd9360` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0012` | `base` | `d` | `7b904a02ebaa810b565c85d7f98e0f8940fd9360` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0013` | `base` | `d` | `7b904a02ebaa810b565c85d7f98e0f8940fd9360` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0014` | `base` | `d` | `7b904a02ebaa810b565c85d7f98e0f8940fd9360` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0015` | `base` | `d` | `7b904a02ebaa810b565c85d7f98e0f8940fd9360` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0016` | `base` | `d` | `7b904a02ebaa810b565c85d7f98e0f8940fd9360` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0017` | `base` | `d` | `7b904a02ebaa810b565c85d7f98e0f8940fd9360` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0018` | `base` | `d` | `7b904a02ebaa810b565c85d7f98e0f8940fd9360` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0019` | `base` | `d` | `7b904a02ebaa810b565c85d7f98e0f8940fd9360` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0020` | `base` | `d` | `7b904a02ebaa810b565c85d7f98e0f8940fd9360` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0021` | `base` | `d` | `7b904a02ebaa810b565c85d7f98e0f8940fd9360` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0022` | `base` | `d` | `7b904a02ebaa810b565c85d7f98e0f8940fd9360` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0023` | `base` | `d` | `7b904a02ebaa810b565c85d7f98e0f8940fd9360` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0024` | `base` | `d`, `g` | `7b904a02ebaa810b565c85d7f98e0f8940fd9360` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0025` | `base` | `d` | `7b904a02ebaa810b565c85d7f98e0f8940fd9360` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0026` | `base` | `d` | `7b904a02ebaa810b565c85d7f98e0f8940fd9360` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0027` | `base` | `d` | `7b904a02ebaa810b565c85d7f98e0f8940fd9360` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0028` | `base` | `d` | `7b904a02ebaa810b565c85d7f98e0f8940fd9360` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0029` | `base` | `d` | `7b904a02ebaa810b565c85d7f98e0f8940fd9360` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0030` | `base` | `d` | `7b904a02ebaa810b565c85d7f98e0f8940fd9360` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0031` | `base`, `conflict`, `empty-proposal`, `foreign`, `missing-domain`, `omit`, `part`, `real`, `sub-discover`, `sub-propose`, `tie`, `tie-unknown`, `unknown-rival`, `wrong-discover`, `wrong-propose` | `d`, `g` | `7b904a02ebaa810b565c85d7f98e0f8940fd9360` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0032` | `base` | `d` | `7b904a02ebaa810b565c85d7f98e0f8940fd9360` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0033` | `base` | `d` | `7b904a02ebaa810b565c85d7f98e0f8940fd9360` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0034` | `base` | `d` | `7b904a02ebaa810b565c85d7f98e0f8940fd9360` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0035` | `base` | `d` | `7b904a02ebaa810b565c85d7f98e0f8940fd9360` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0036` | `base` | `d` | `7b904a02ebaa810b565c85d7f98e0f8940fd9360` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0037` | `base` | `d` | `7b904a02ebaa810b565c85d7f98e0f8940fd9360` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0038` | `base` | `d` | `7b904a02ebaa810b565c85d7f98e0f8940fd9360` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0039` | `base`, `denied`, `uncommissioned` | `d` | `7b904a02ebaa810b565c85d7f98e0f8940fd9360` |
| [#322](https://github.com/jscott3201/open-control-library/issues/322) | closes [#322](https://github.com/jscott3201/open-control-library/issues/322) | `VAV-0004` | `base` | `c`, `g` | `0fd1fa5980b7ebb9ec9e6de2a71bb0950ffa1346` |
| [#322](https://github.com/jscott3201/open-control-library/issues/322) | closes [#322](https://github.com/jscott3201/open-control-library/issues/322) | `AHU-0006` | `base` | `c`, `g` | `0fd1fa5980b7ebb9ec9e6de2a71bb0950ffa1346` |
| [#322](https://github.com/jscott3201/open-control-library/issues/322) | closes [#322](https://github.com/jscott3201/open-control-library/issues/322) | `AHU-0021` | `base` | `c`, `g` | `0fd1fa5980b7ebb9ec9e6de2a71bb0950ffa1346` |
| [#322](https://github.com/jscott3201/open-control-library/issues/322) | closes [#322](https://github.com/jscott3201/open-control-library/issues/322) | `AHU-0030` | `base` | `c`, `g` | `0fd1fa5980b7ebb9ec9e6de2a71bb0950ffa1346` |
| [#322](https://github.com/jscott3201/open-control-library/issues/322) | closes [#322](https://github.com/jscott3201/open-control-library/issues/322) | `RTU-0005` | `base` | `c`, `g` | `0fd1fa5980b7ebb9ec9e6de2a71bb0950ffa1346` |
| [#322](https://github.com/jscott3201/open-control-library/issues/322) | closes [#322](https://github.com/jscott3201/open-control-library/issues/322) | `RTU-0006` | `base` | `c`, `g` | `0fd1fa5980b7ebb9ec9e6de2a71bb0950ffa1346` |
| [#322](https://github.com/jscott3201/open-control-library/issues/322) | closes [#322](https://github.com/jscott3201/open-control-library/issues/322) | `ERV-0001` | `base` | `c`, `g` | `0fd1fa5980b7ebb9ec9e6de2a71bb0950ffa1346` |
| [#322](https://github.com/jscott3201/open-control-library/issues/322) | closes [#322](https://github.com/jscott3201/open-control-library/issues/322) | `HP-0001` | `base` | `c`, `g` | `0fd1fa5980b7ebb9ec9e6de2a71bb0950ffa1346` |
| [#322](https://github.com/jscott3201/open-control-library/issues/322) | closes [#322](https://github.com/jscott3201/open-control-library/issues/322) | `HW-0002` | `base` | `c`, `g` | `0fd1fa5980b7ebb9ec9e6de2a71bb0950ffa1346` |
| [#322](https://github.com/jscott3201/open-control-library/issues/322) | closes [#322](https://github.com/jscott3201/open-control-library/issues/322) | `CHW-0001` | `base` | `c`, `g` | `0fd1fa5980b7ebb9ec9e6de2a71bb0950ffa1346` |
| [#322](https://github.com/jscott3201/open-control-library/issues/322) | closes [#322](https://github.com/jscott3201/open-control-library/issues/322) | `AHU-0006` | `base` | `c` | `80369d363f008a08bb7473fe690d655b535463f3` |

For #266, which moved both rules to sampled counters, the script reproduced
all six committed locks on base `48bc61c`. On the branch only the two `base`
requests and their envelopes moved: `cxf_sha256`, the commit and digest of
`c` and `g`, and the envelopes' `request_sha256`. Their `d` source and every
other request are byte-identical, and so are all 161 answer bodies (the
baseline answer digest is still `17918cad`).

For #267, which moved CHW-0009, PMP-0004, RTU-0001 and TOWER-0003 to
sampled start counters, the script reproduced all six committed locks on
base `307f050`. On the branch only those four rules' `base` requests and
their envelopes moved, in the same fields as for #266, and the registry
digest moved with their new content IDs. Every other request is
byte-identical, and so are all 161 answer bodies (the baseline answer digest
is still `17918cad`).

For #267's second half, which moved HP-0002 and HW-0001 to sampled start
counters and corrected one sentence of HW-0012's card, the script reproduced
all six committed locks on base `885a71a`. On the branch only those three
rules' `base` requests and their envelopes moved: `cxf_sha256` and the `c`
and `g` sources for HP-0002 and HW-0001, and the `c` source alone for
HW-0012, whose CXF is unchanged. The registry digest moved with them. Every
other request is byte-identical, and so are all 161 answer bodies (the
baseline answer digest is still `17918cad`).

For #304, the first family step of #287, the script reproduced all six
committed locks on base `86cc2ac7`. This change also moves answers, which the
next section records. All 55 ahu requests and their envelopes moved, because
each cites the ahu dictionary (`d`): 39 `base`, 14 fan scenarios on AHU-0031
and 2 on AHU-0039. The 23 bundles whose records changed also moved
`cxf_sha256` and `g`. Every request of another family is byte-identical.

For #305, the second family step, the script reproduced all six committed
locks on base `06e0bab8`. The same 55 ahu requests and their envelopes moved,
because each cites the ahu dictionary (`d`), and answers move too
([Re-freezes](#re-freezes)). AHU-0001, AHU-0024 and AHU-0031 also moved
`cxf_sha256`, `g` and the quantity, required and delivered, of each use of key
11 or 12. So did the 14 fan scenarios, which copy AHU-0031's request. Every
request of another family is byte-identical.

For #322, which guarded the divisor of ten rules before the division, the
script reproduced all six committed locks on base `37b6f1f4`. On the branch
only those ten rules' `base` requests and their envelopes moved: `cxf_sha256`
and the `c` and `g` sources. The registry digest moved with their new content
IDs. AHU-0006, AHU-0021 and AHU-0030 keep `d` at `7b904a02`. Every other
request is byte-identical, and so are all 161 answer bodies (the baseline
answer digest is still `6c699bc2`). Its fix round rewrote one AHU-0006
scenario description, which moves the card's `spec_id`. Measured from
`beb7cad7`, the script showed only AHU-0006's `base` request and envelope
moving, on `c`, which the last row cites at `80369d36`; the answers again
stayed byte-identical.

Each cited commit is on the branch of its pull request, and GitHub keeps it
under `refs/pull/<number>/head` after the squash merge. Fetch it with
`git fetch origin refs/pull/278/head`, then read a cited file with
`git show 76388feb:faults/ahu/AHU-0004/card.md`; #267's commit
`99ab4bdc` is under `refs/pull/280/head`, `6ea84444` under
`refs/pull/281/head`, `7675f7ae` under `refs/pull/313/head`, `7b904a02`
under the head of the pull request that closes #305, and `0fd1fa59` and
`80369d36` under the head of the pull request that closes #322. Nothing in the repository
resolves a cited commit: the tests digest the files in the tree, so a clone
without it passes every check.

## Re-freezes

A mapping review under
[Confirming point mappings](../../../../../docs/design/confirming-point-mappings.md)
moves answer bodies on purpose. Its author writes the new answers by hand,
from the worksheet and the exchange contract, and runs nothing that binds. An
independent reviewer clears the worksheet and the answers, and records their
digests on the issue, before anyone runs the binder on them. The requests move
too, and are recorded under [Re-pins](#re-pins). The table has one row per use
whose form changed.

| Issue | Pull request | Bundle | Key | Old form | New form |
| --- | --- | --- | ---: | --- | --- |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0002` | 3 | `T?` | `C+` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0003` | 3 | `T?` | `C+` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0004` | 22 | `T*` | `C+` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0005` | 3 | `T?` | `C+` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0006` | 3 | `T?` | `C+` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0007` | 6 | `T?` | `C+` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0008` | 3 | `T?` | `C+` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0010` | 3 | `T?` | `C+` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0012` | 3 | `T?` | `C+` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0013` | 7 | `T?` | `C+` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0014` | 3 | `T?` | `C+` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0015` | 3 | `T?` | `C+` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0016` | 6 | `T?` | `C+` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0016` | 7 | `T?` | `C+` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0017` | 7 | `T?` | `C+` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0021` | 3 | `T?` | `C+` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0025` | 6 | `T?` | `C+` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0025` | 7 | `T?` | `C+` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0028` | 3 | `T?` | `C+` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0029` | 6 | `T?` | `C+` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0029` | 7 | `T?` | `C+` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0030` | 3 | `T?` | `C+` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0030` | 6 | `T?` | `C+` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0034` | 7 | `T?` | `C+` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0035` | 23 | `U*` | `T*` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0036` | 24 | `U*` | `T*` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0036` | 25 | `U*` | `T*` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0038` | 7 | `T?` | `C+` |
| [#304](https://github.com/jscott3201/open-control-library/issues/304) | closes [#304](https://github.com/jscott3201/open-control-library/issues/304) | `AHU-0038` | 26 | `U*` | `T*` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0001` | 11 | `T?` | `C+` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0001` | 12 | `T?` | `C+` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0024` | 12 | `T?` | `C+` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0031` | 11 | `T?` | `C+` |
| [#305](https://github.com/jscott3201/open-control-library/issues/305) | closes [#305](https://github.com/jscott3201/open-control-library/issues/305) | `AHU-0031` | 12 | `T?` | `C+` |

For #304 these 29 uses are the only answer rows that moved, in 23 `base`
answer bodies. Keys 3, 6, 7 and 22 are confirmed (25 uses). Keys 3, 6 and 7
also cite a quantity now, and key 22 is a direct reading and carries no
derivation. Keys 23–26 gain the flag `true` and stay tentative. The
determinate uses go from 164 to 189. Nineteen plans become eligible, 22 to
41: AHU-0002 to AHU-0008, AHU-0010, AHU-0012 to AHU-0017, AHU-0021, AHU-0025,
AHU-0028, AHU-0030 and AHU-0034. The nine routine rows, the 22 site answers
and the 88 detached controls are byte-identical.

For #305 these 5 uses are the only baseline rows that moved, in 3 `base`
answer bodies. Keys 11 and 12 are confirmed and cite `PressureDifference`. The
determinate uses go from 189 to 194. No plan becomes eligible: AHU-0001 keeps
key 10, AHU-0024 keys 19 and 20, and AHU-0031 key 14. The 14 fan site answers
copy the two rows from AHU-0031, so 28 of their rows move from `T?` to `C+`
with no change to `private/fan.txt`. The other 8 site answers, the nine routine
rows and the 88 detached controls are byte-identical.

## Reproduce the freeze

In the gate Python environment with the pinned `target/ontology/Brick.ttl`
cache, run `python -m unittest discover -s tools/lint/tests -p 'test_binding*.py'`.
The ordinary tests rebuild the index from the two already pinned source
files. For full offline reproduction, additionally supply `pins/upstream.json`
from `jscott3201/open-control-ontology` at `3fcde558b71e05a68a8fc29bbb829bd22198f3da`
(SHA-256 `dfb1581137c848adb44279575894de342746dbd76ecd87c9a37f189a56634af6`).
Run `python -m tools.lint.tests.binding_index target/ontology/Brick.ttl PATH_TO_UPSTREAM_JSON`
and redirect stdout to scratch. The extractor checks the manifest and raw
hashes before parsing and rejects changed output before writing bytes.

| Frozen bytes | SHA-256 |
| --- | --- |
| Brick 1.5.0 `Brick.ttl` | `f665c93e5426a66257a8f34173ceb87a4674b9b15286e0390a5a61cfb905f8a9` |
| OCO 0.1.0 `brick-extension.nt` | `7a210a0df063cc3592bd677dbee8e8ba16a061a5fd23c2e2b182d798b8933ee7` |
| Equipment index, 49,390 bytes, 442 explicit edges, 369 distinct children | `4c862d90558179af2cd6eb06cd6d9bb59ea7885bc4aab7301ca918e74c1ab7b4` |
| 161 complete requests | `dfae7e91ec7de9080f6a5041d9b8aa8b31e477735328ecfed722eedca653afbc` |
| 161 private answer envelopes | `e5920fbb0285d7abe2d970429438d2f45ad713428010786fea779c560447fed1` |

Inspect the two byte sets separately in the gate Python environment:

```python
from tools.lint.tests.binding_index import pinned_equipment
from tools.lint.tests.binding_sites import frozen_requests

requests = frozen_requests(pinned_equipment())
original = requests["AHU-0031", "base"]

# Library tests only; never pass these answers to a producer.
from tools.lint.tests.binding_private_sites import frozen_answers

answers = frozen_answers(requests)
private = answers["AHU-0031", "base"]
```

Each object uses `encoded`: compact recursively sorted-key UTF-8 JSON,
literal Unicode, no BOM, exactly one final LF. Each `request_sha256`
hashes that single original request including its LF. For each aggregate,
sort the 139 baseline and 22 site keys together by `(bundle, scenario)`
in UTF-8 order. Concatenate the corresponding encoded objects without
another delimiter or array wrapper, then SHA-256 the whole stream. The
answer stream includes schema, request digest and complete reviewed result.
The 88 detached controls retain their own locks. Permutations compare the
same result without replacing the original request bytes or digest.

No synthetic cycle belongs in these bytes.
Producer key reconciliation (`required_inputs`, `oce doc --json`), native
boundary admission and actual result comparison require Engine or a separately
qualified pin. The private cycle and shared-path counters cannot be exercised
by replacing the public pinned index. The Engine owns public index replacement
refusal, duplicate or dangling request rejection (including deleting a still
referenced method), byte/term/traversal/assignment/report limits, CLI exits
and atomic failure. Only that implementation can measure charges and emitted
bytes, prove equal content ID across record edits, or prove permutation
invariance of its decisions. The local tests check permutation of fact
references, request hash sensitivity and answer integrity, not those claims.
