# Reading the binding evidence

Start with [AHU-0031](../../../../../docs/design/binding-exchange.md#worked-baseline-ahu-0031).
This is **frozen Library evidence**, not producer output. `5ce3e70e` through
`a783d847` differs only in the exchange note and its changelog entry. Source
checks pin the registry (including card and CXF hashes) and the sorted
`sha256␠␠path LF` listing of 15 dictionaries and two interfaces. No annotation
or prior subject table supplies answers. Two reviewers cleared the independently
authored decisions at `376f320` before the index and envelope freeze. A bundle
change that an issue calls for, and that leaves every answer body
byte-identical, re-pins by the steps under [Re-pins](#re-pins). So does a change
of the request format (#345). A mapping
review that moves an answer body on purpose re-freezes it by hand, under an
independent clearance ([Re-freezes](#re-freezes)). Never bless any other
difference by rerunning a writer.

| Baseline | Bundles | Determinate | Insufficient | Incompatible | Ambiguous | Eligible |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Verified faults | 141 | 201 | 174 | 0 | 0 | 45 |
| Reference routines | 2 | 0 | 9 | 0 | 0 | 0 |

The 174 include 137 provisional, 19 unspecified and 18 confirmed uses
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
imported zone dictionary and interface respectively, each named by its
repository path and SHA-256 digest. Each input cites `c,g` and its defining
source.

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
hash or source rows. `binding_private_synthetic.synthetic_result(case)`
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

## Provided controls

**42 more controls** have a row in the
[`provided`](../../../../../docs/design/binding-exchange.md#inputs-that-the-host-provides) table:
28 results (29 decisions: 5 provided, 1 determinate, 11 insufficient, 12 incompatible; 5 eligible
plans) and 14 requests that the reader refuses. No count above includes them. The exchange lists
[each case and its answer](../../../../../docs/design/binding-exchange.md#provided-controls).

They are complete frozen requests, unlike the detached controls. The bundle is `SYN-PROVIDED`,
the root `urn:open-control-library:bundle:syn_provided`, and the row in question is `px`, about input `x`.

* `provided.txt`: a `subject` line names `binding_subjects/provided-<subject>`, the handle of the
  row's text and each use as `id:fields:quantity:scale:unit:scopes` (fields as in `models.txt`;
  context, anchor and served as in `binding_requests.LOCATIONS`). A `case` line names its subject
  and edits. `binding_provided.py` spells out each edit. No case depends on another.
* `binding_subjects/provided-*`: 20 more test-only graphs, all with that root. The qualification
  checks each one's fresh emission, committed bytes and required inputs with the pinned `oce`.
* `provided-commissioning.txt`: the exact computation texts, cited as `fixture`. It is separate
  from `commissioning.txt`, whose digest the detached controls cite.
* `private/provided.txt`: `eligible`, then per input
  `id:claims:candidates:decision:selected:reasons:facts`, each fact spelled out; or `refused` and
  the detail of `invalid-request`. `private/provided-prose.txt` holds the texts of the claims.
  Claims `9` and `19` are phrasebook entries. `binding_private_provided.py` has the others.

**What decides them.** `binding_qualification.py` sends each frozen request to the pinned `oce bind`
as it is, and again with its rows reversed. It compares the whole report with the answer, or with
the one detail of a refusal. `test_binding_provided.py` holds that each refused request is a
decided one with one defect added, or two in `uncited-and-proposed`, so nothing else in it is
refused. The fan row of `beside-point`, and its site facts, are those of `fan-proof`.

Until engine 0.14.0 no Engine read the table. The answers were written before one did, and a
separate reading of the exchange checked them. The Engine then gave the same 42 answers.

The CLI accepts the reviewed index only, so a class that passes by a chain, or one that has a
second chain to `oco:DerivedSignal`, cannot be a request here. The Engine's own tests cover both,
and `binding_traversal.py` requires those two to pass at the pin. The pinned ontology has no named
subclass of `oco:SoftwareSignal` outside `oco:DerivedSignal`. An ontology release that adds one
moves `index_sha256` in every request: re-freeze them then, and add a control whose class passes
by a chain.

## Re-pins

A bundle or dictionary change that an issue calls for moves the requests
that cite it. A request names each source by its repository path and raw
SHA-256 digest, `[id, path, sha256]`, so a re-pin cites no commit. Re-pin in
three steps:

1. Measure an export of the base commit and the branch with
   `python3 tools/lint/tests/binding_locks.py BASE_ROOT BRANCH_ROOT`. On the
   base it must reproduce every committed lock.
2. Show all 165 answer bodies byte-identical, and the provided answers too. A change that moves an answer
   is not a re-pin; it needs a new decision on its issue. When rules leave or
   enter the library, show it for every rule in both trees, and say in the entry
   where the answers of the new rules come from. The answer bodies
   never read bundle bytes, so this step shows only that no answer was
   edited. The evidence that the Engine's behaviour is unchanged is CI's
   comparison with the pinned `oce bind` (`binding_qualification.py`).
3. In the same change, run `python3 tools/update_digests.py --write`. It
   writes every lock that moved: the digests of the requests and of the
   envelopes, here and in the test modules, the digests of `registry.json` and
   of the dictionaries, and the fixture listing digest in
   `binding_qualification.py` and the exchange note. It lists the requests that
   moved since the merge base with `origin/development`, by field and source. It stops when an answer or
   a cleared text moved, and never writes their digests
   ([Re-freezes](#re-freezes)). Then record an entry below, in merge order: the
   issue, the base, what moved and what did not. Run the command again after
   that, because the entry changes this file.

Until #284 each source also cited a 40-hex commit, and the entries before it
describe requests in that form.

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
moving, on `c`, which it cited at `80369d36`; the answers again stayed
byte-identical.

For #310, which advanced `ENGINE_PIN` to `00ee4ddd` (0.13.0), and #284,
which that pin requires, the script reproduced all six committed locks on
base `31d4abed`. On the branch all 161 requests and their envelopes moved, in
`cxf_sha256` and `sources` alone: every source row lost its commit, and the
`c` and `g` digests of every bundle moved with the new stamps and the
re-emitted CXF. Every `d`, `z`, `i` and `stroke` digest is unchanged. The
registry digest moved with the new content IDs. All 161 answer bodies are
byte-identical (the baseline answer digest is still `6c699bc2`).

For #329, which guarded RTU-0007's divisor and reworded the
`cond_split_baseline` row's `notes` in the rtu dictionary, the script
reproduced all six committed locks on base `90ddb78b`. On the branch all 11
rtu `base` requests and their envelopes moved, because each cites the rtu
dictionary (`d`). RTU-0007 also moved `cxf_sha256`, `c` and `g`. The registry
digest and the dictionary listing digest moved with them. Every other request
is byte-identical, and so are all 161 answer bodies (the baseline answer
digest is still `6c699bc2`).

For #359, which corrected three fault relations, the script reproduced all
six committed locks on base `f2190f46`. On the branch only the `base` requests
of RTU-0003, RTU-0004, VAV-0003, VAV-0008, VAV-0010, VFD-0001 and VFD-0005 and
their envelopes moved, on the `c` source alone: the cards changed and no CXF
did. The registry digest moved with the card bytes it lists; no content ID did.
Every other request is byte-identical, and so are all 161 answer bodies (the
baseline answer digest is still `6c699bc2`).

For #360, which let AHU-0002 and AHU-0003 report beside AHU-0028, the script
reproduced all six committed locks on base `41f2d910`. On the branch only the
`base` requests of AHU-0002, AHU-0003, AHU-0028, AHU-0032, SYS-0005 and SYS-0010
and their envelopes moved, on the `c` source alone: the cards changed and no CXF
did. The registry digest moved with the card bytes it lists; no content ID did.
Every other request is byte-identical, and so are all 161 answer bodies (the
baseline answer digest is still `6c699bc2`).

For #327, which took the 2 h baseline out of AHU-0022, the
script reproduced all six committed locks on base `86b8191e`. On the branch
AHU-0022's `base` request moved in `cxf_sha256` and the `c` and `g` sources. The
`base` requests of AHU-0033, SYS-0006, VAV-0005 and VFD-0004 moved on `c` alone,
because their cards described AHU-0022 as it was before, and so did VAV-0005's
`fan-damper` and `zone-damper` site requests. The seven envelopes and the registry
digest moved with them. Every other request is byte-identical, and so are all 161
answer bodies (the baseline answer digest is still `6c699bc2`).

For #412, which made HW-0011, VAV-0005 and VFD-0004 wait for full averages after a
start, the script reproduced all six committed locks on base `7dc89eb1`. On the
branch the `base` requests of these three and VAV-0005's `fan-damper` and
`zone-damper` site requests moved in `cxf_sha256` and the `c` and `g` sources. Their
envelopes and the registry digest moved with them. Every other request is
byte-identical, and so are all 161 answer bodies (the baseline answer digest is
still `6c699bc2`).

For #206, which moved AHU-0029's mechanical cooling code from 3 to 4 and reworded
the `Expected_Operating_Mode` row's `description` and `notes` in the ahu dictionary,
the script reproduced all six committed locks on base `940fe443`. On the branch the
same 55 ahu requests as for #304 and their envelopes moved, because each cites the
ahu dictionary (`d`). AHU-0029's `base` request also moved in `cxf_sha256` and the
`c` and `g` sources. The registry digest and the dictionary listing digest moved with
them. Every request of another family is byte-identical, and so are all 161 answer
bodies (the baseline answer digest is still `6c699bc2`).

For #208, which subtracts the fan heat from AHU-0014's threshold, the script
reproduced all six committed locks on base `c5a4b7d7`. On the branch AHU-0014's
`base` request moved in `cxf_sha256` and the `c` and `g` sources. The `base`
requests of AHU-0015 and FCU-0004 moved on `c` alone, because their cards described
the old threshold. The three envelopes and the registry digest moved with them. Every
other request is byte-identical, and so are all 161 answer bodies (the baseline
answer digest is still `6c699bc2`).

For #330, which gave 14 rules' cards a smallest value for their divisor, gave RTU-0002's
card the reason it states none, and gave RTU-0007 one scenario and two mutants, the script
reproduced all six committed locks on base `321e6035`. On the branch only the `base` requests of
AHU-0006, AHU-0021, AHU-0030, CHW-0001, ERV-0001, HP-0001, HW-0002, RTU-0002, RTU-0005,
RTU-0006, RTU-0007, VAV-0004, VAV-0007, VAV-0008 and VAV-0009 and their envelopes moved, on
the `c` source alone: the cards changed and no CXF did. The registry digest moved with the
card, vector, receipt and mutant bytes it lists; no content ID did. Every other request is
byte-identical, and so are all 161 answer bodies (the baseline answer digest is still
`6c699bc2`).

For #323, which made AHU-0017 and AHU-0034 judge only above a temperature difference
and publish that as an output, the script reproduced all six committed locks on base
`98473a7e`. On the branch the `base` requests of these two moved in `cxf_sha256` and the
`c` and `g` sources. AHU-0037's `base` request moved on `c` alone, because its card
compares it with both and no longer lists a freeze loop as a cause. The three
envelopes and the registry digest moved with them. Every other request is
byte-identical, and so are all 161 answer bodies (the baseline answer digest is still
`6c699bc2`).

For #324, which starts VAV-0003's band above the heating setpoint and corrects the cards
that describe it, the script reproduced all six committed locks on base `ce1247ea`. On the
branch VAV-0003's `base` request moved in `cxf_sha256` and the `c` and `g` sources. The `base`
requests of VAV-0001, VAV-0002, VAV-0006, VAV-0008, VAV-0009 and VAV-0010 moved on `c` alone.
The seven envelopes and the registry digest moved with them. Every other request is
byte-identical, and so are all 161 answer bodies (the baseline answer digest is still
`6c699bc2`).

For #192, #173 and #205, which correct texts on 22 cards (VAV-0009's airflow gate is
from #371) and the `Heat_Exchanger_Effectiveness` row's `description` and `notes` in the
hx dictionary, the script reproduced all six committed locks on base `da0781fd`. On the
branch the three hx `base` requests moved, because each cites the hx dictionary (`d`);
HX-0001's moved on `c` too. The `base` requests of AHU-0006, AHU-0008 to AHU-0015, AHU-0017, AHU-0023, AHU-0024,
FCU-0001, FPB-0003, HP-0002, HW-0009, PMP-0003, RTU-0004, TOWER-0003, VAV-0009 and
VFD-0004 moved on `c` alone: the cards changed and no CXF did. The 24 envelopes, the
registry digest and the dictionary listing digest moved with them; no content ID did.
Every other request is byte-identical, and so are all 161 answer bodies (the baseline
answer digest is still `6c699bc2`).

For #209 and #241, which replaced AHU-0039, FCU-0006, FPB-0001 and TOWER-0004 with a
start rule and a stop rule each, the script reproduced all six committed locks on base
`1b0bd344`. The set of requests changed. The four `base` requests left, those of
AHU-0040, AHU-0041, FCU-0008, FCU-0009, FPB-0007, FPB-0008, TOWER-0007 and TOWER-0008
entered, and the two site requests of AHU-0039 are now AHU-0040's. No mapping was
reviewed: a new rule reads the same two confirmed points as the rule it replaces and needs
the same proof that both belong to one fan. Its lines in `requests.txt` and
`private/answers.txt` are the old lines with the new id, and its answer body is the old
body with the new id, as are those of the two site requests. So the determinate uses
go from 194 to 202 and the eligible plans from 41 to 45.

Of the requests in both trees 69 moved, in `sources` alone. The ahu and tower dictionaries
(`d`) name the new rules in their notes, which moves 38 ahu and 5 tower `base` requests
and the 14 fan scenarios on AHU-0031. The cards (`c`) of 15 rules name them: ERV-0004,
FCU-0001 to FCU-0005, FPB-0002 to FPB-0004, HP-0007, RTU-0006, RTU-0010, TOWER-0001,
TOWER-0003 and TOWER-0005. The registry digest and the dictionary listing digest moved with them. Every
other request is byte-identical, and so are the 155 answer bodies in both trees. The
baseline answer digest is now `a6008de6`, because the set of rules changed.

For #345, which adds the [`provided`](../../../../../docs/design/binding-exchange.md#inputs-that-the-host-provides)
table to the exchange, the script reproduced all six committed locks on base `124dd78f`. On the
branch all 165 requests moved in `host` alone: each gained `"provided":[]` and nothing else. Their
envelopes moved with them, in `request_sha256` alone. The 88 detached controls gained the same
empty table. All 165 answer bodies and the 88 detached answers are byte-identical (the baseline
answer digest is still `a6008de6`), and so is the registry. What the pinned Engine reads did not
move: the digest of the requests without the table is `16e5f414`, which was the digest of the
frozen requests on the base. The 42 provided controls are new, and so are four files here.

For #208, whose card gained its first measured result, and #429, which bound the tower fan proof rules
to a second playbook, the script reproduced every committed lock on base `08439637`. On the branch only
the `base` requests of AHU-0014, TOWER-0007 and TOWER-0008 and their envelopes moved, on the `c` source
alone: the cards changed and no CXF did. What the pinned Engine reads moved with them. The registry
digest moved with the card bytes it lists; no content ID did. Every other request is byte-identical, and
so are all 165 answer bodies (the baseline answer digest is still `a6008de6`) and the provided controls.

For #363, which makes RTU-0002 read mixed air instead of return air, the script reproduced every
committed lock on base `78ad9f4e`. This change also moves one answer, which the
[next section](#re-freezes) records. On the branch RTU-0002's `base` request moved in `cxf_sha256`,
in the site facts of the replaced point and in all three sources. The `base` requests of the other
ten rtu rules moved on `d`, because the `Stages_Status__Compressor` row's `notes` in the rtu
dictionary name the new limit. RTU-0001, RTU-0003, RTU-0007 and RTU-0009 also moved on `c`, and
HP-0001 on `c` alone: their cards described RTU-0002 as it was before. The 12 envelopes, the
registry digest and the dictionary listing digest moved with them. Every other request is
byte-identical, and so are the other 164 answer bodies and the provided controls. The baseline
answer digest is now
`0d59583d`.

For #364, which defines the inputs that a host computes, the script reproduced every committed lock
on base `54af1695`. This change also moves three answers, which the [next section](#re-freezes)
records. The `description` and `notes` of rows in the ahu, rtu, sys, vav and chw dictionaries
changed, the derivation of the sys row `Occupied_Mode_Status`, and the texts of ten cards. On the
branch the 80 `base` requests of these families and 18 of the 22 site requests (16 for AHU-0031 and
AHU-0040, 2 for VAV-0005) moved on `d`. AHU-0018, AHU-0019, AHU-0026, AHU-0035, CHW-0001, SYS-0003,
SYS-0004, SYS-0008, VAV-0001 and VAV-0002 also moved on `c`. SYS-0003, SYS-0004 and SYS-0008 also
moved in `cxf_sha256` and on `g`: their graphs carry the corrected derivation as a record, which no
content ID covers. No request moved in any other field. The 98 envelopes, the registry digest and
the dictionary listing digest moved with them. Every other request is byte-identical, and so are the
other 162 answer bodies and the provided controls. The baseline answer digest is now `91f12e39`.

For #365, which corrects the preconditions and the causes on 16 air handler cards, the script
reproduced every committed lock on base `2646554c`. On the branch the `base` requests of AHU-0002,
AHU-0009, AHU-0011, AHU-0016, AHU-0017, AHU-0018, AHU-0019, AHU-0020, AHU-0025, AHU-0026, AHU-0028,
AHU-0030, AHU-0031, AHU-0034, AHU-0037 and AHU-0038 moved on `c` alone, and so did the 14 fan
scenarios on AHU-0031, which cite its card. The 30 envelopes and the registry digest moved with
them. Every other request is byte-identical, and so are all 165 answer bodies and the provided
controls (the baseline answer digest is still `91f12e39`).

For #366 and #392, which correct the gates and causes on the cards of 13 packaged unit, heat pump
and recovery unit rules and the restart wording on five cards, the script reproduced every
committed lock on base `ae9ea976`. On the branch the `base` requests of AHU-0027, AHU-0035,
ERV-0001, ERV-0002, ERV-0005, HP-0001, HP-0002, HP-0003, HP-0005, RTU-0003, RTU-0004, RTU-0005,
RTU-0006, RTU-0009, RTU-0011, VAV-0002 and VAV-0010 moved on `c` alone. Their envelopes and the
registry digest moved with them. Every other request is byte-identical, and so are all 165 answer
bodies and the provided controls (the baseline answer digest is still `91f12e39`).

For #446, which narrows the gates of AHU-0031 and AHU-0037 and corrects texts on five more cards,
the script reproduced every committed lock on base `722c052e`. On the branch the `base` requests of
AHU-0017, AHU-0024, AHU-0031, AHU-0034, AHU-0037, ERV-0001 and RTU-0004 moved on `c` alone, and so
did the 14 fan scenarios on AHU-0031, which cite its card. The 21 envelopes and the registry digest
moved with them. Every other request is byte-identical, and so are all 165 answer bodies and the
provided controls (the baseline answer digest is still `91f12e39`).

For #346, which advances `ENGINE_PIN` to `e0f3815f` (0.14.0), the script reproduced every committed
lock on base `165ba0bb`. Every bundle is emitted, verified and stamped again, so on the branch all 165
requests moved in `cxf_sha256` and in the digests of their sources `c` and `g`. No other field moved.
The 165 envelopes, the 42 provided requests and their envelopes, and the registry digest moved with
them. All 165 answer bodies are byte-identical (the baseline answer digest is still
`91f12e39`), and so are the answers of the provided controls. The Engine now reads the frozen
bytes as they are, so the lock of the requests without their empty table is gone.

For #459, #460 and #346, which say when a host keeps a rule running and when it starts it fresh,
where a healthy reset rests, and correct other texts, on 37 cards, the script reproduced every
committed lock on base `89575790`. On the branch the `base` requests of AHU-0004, AHU-0031,
AHU-0034, CHW-0001, CHW-0002, CHW-0003, CHW-0005, CHW-0006, CHW-0009, FCU-0001, FPB-0004, FPB-0005,
HP-0002, HP-0004, HP-0005, HP-0006, HW-0001, HW-0002, HW-0004, HW-0006, HW-0008, HW-0012, HX-0001,
PMP-0004, PMP-0006, RTU-0001, RTU-0002, RTU-0003, RTU-0006, RTU-0007, RTU-0008, RTU-0009, RTU-0011,
TOWER-0002, TOWER-0003, VAV-0003 and VFD-0001 moved on `c` alone, and so did the 14 fan scenarios on
AHU-0031, which cite its card. The 51 envelopes and the registry digest moved with them. Every other
request is byte-identical, and so are all 165 answer bodies and the provided controls (the baseline
answer digest is still `91f12e39`).

For #470, which adds the command of step 3, no request, envelope or answer moved, and no bundle.
This file changed, and with it the fixture listing digest. The answers of the provided controls
have a digest of their own now, `RESULTS_SHA256`: the one they had also covers their requests. Their
commissioning text has one too, `PROVIDED_COMMISSIONING_SHA256`.

For #367 and #243, which correct gates, causes and the pump estimate on eight chilled water and tower
cards, a reference on HW-0005 and two notes of the chw dictionary, the script reproduced every committed lock on base
`c5318eb1`. On the branch the `base` requests of CHW-0003, CHW-0004, CHW-0005 and CHW-0006 moved on
`c` and `d`, those of HW-0005, TOWER-0001, TOWER-0002, TOWER-0003 and TOWER-0006 on `c` alone, and
those of CHW-0001, CHW-0002, CHW-0007, CHW-0008 and CHW-0009 on `d` alone. The 14 envelopes, the registry
digest and the dictionary listing digest moved with them. Every other request is byte-identical, and
so are all 165 answer bodies and the provided controls (the baseline answer digest is still
`91f12e39`).

For #367 and #243, which correct gates, causes and pump estimates on fifteen hot water, pump, drive
and tower cards, say on five chilled water cards what motor current is worth as the load, and correct
one note of the chw and two of the hw dictionary, the script reproduced every committed lock on base
`7f557934`. On the branch the `base` requests of CHW-0002, CHW-0004, CHW-0005, CHW-0006, CHW-0007,
HW-0001, HW-0003, HW-0004, HW-0005 and HW-0006 moved on `c` and `d`, and so did the four site
scenarios on HW-0003, which cite its card. Those of CHW-0001, CHW-0003, CHW-0008, CHW-0009, HW-0002,
HW-0007, HW-0008, HW-0009, HW-0010, HW-0011 and HW-0012 moved on `d` alone, and those of PMP-0001,
PMP-0002, PMP-0003, PMP-0005, PMP-0006, TOWER-0001, VFD-0001, VFD-0002, VFD-0003 and VFD-0004 on `c`
alone. The 35 envelopes, the registry digest and the dictionary listing digest moved with them. Every
other request is byte-identical, and so are all 165 answer bodies and the provided controls (the
baseline answer digest is still `91f12e39`).

For #495, which says on the eight cards that count starts or changes how close the readings must be,
and adds one sentence to the note of each counted status in the ahu, chw, fcu, hp, hw, pmp, rtu and
tower dictionaries, the script reproduced every committed lock on base `66033859`. On the branch the
`base` requests of AHU-0004, CHW-0009, FCU-0001, HP-0002, HW-0001, PMP-0004, RTU-0001 and TOWER-0003
moved on `c` and `d`. Those of the other 93 rules of these eight families moved on `d` alone, and so
did the 20 site scenarios on AHU-0031, AHU-0040 and HW-0003. The 121 envelopes, the registry digest
and the dictionary listing digest moved with them. Every other request is byte-identical, and so are
all 165 answer bodies and the provided controls (the baseline answer digest is still `91f12e39`).

For #487 and #493, which correct scenario descriptions of eight rules and what seven cards say about
fan and pump power, the script reproduced every committed lock on base `507bf5bc`. On the branch the
`base` requests of 15 rules moved, on `c` alone. The cards of CHW-0005, CHW-0006, HW-0004, PMP-0002,
TOWER-0001, TOWER-0002 and VFD-0002 changed only in the `spec_id` of their stamp. CHW-0004 changed in
the `spec_id` and in the note on its simulation run. AHU-0018, AHU-0035, AHU-0041, CHW-0002, SYS-0004,
SYS-0008 and VAV-0002 changed in their text. The 15 envelopes and the registry digest moved with
them. Every other request is byte-identical, and so are all 165 answer bodies and the provided
controls (the baseline answer digest is still `91f12e39`).

For #489, which quotes the title of each step of a playbook that a card cites, corrects the wrong
ones and corrects what eight cards say about their playbook, the script reproduced every committed
lock on base `96c9e348`. On the branch the `base` requests of the 67 rules whose card changed moved,
on `c` alone, and so did the 14 site scenarios on AHU-0031 and the two on VAV-0005, which cite their
cards. The 83 envelopes and the registry digest moved with them. Every other request is
byte-identical, and so are all 165 answer bodies and the provided controls (the baseline answer
digest is still `91f12e39`).

For #500, which gives HP-0002 one shorter limit for the time between two readings, says on AHU-0004
and FCU-0001 how a host cleans the mode and which time each frame carries, and corrects one sentence
on AHU-0002 and AHU-0003, the script reproduced every committed lock on base `3fc11e79`. On the
branch the `base` requests of these five rules moved, on `c` alone. The 5 envelopes and the registry
digest moved with them. Every other request is byte-identical, and so are all 165 answer bodies and
the provided controls (the baseline answer digest is still `91f12e39`).

For #504, which changes the estimation and emissions methods of 17 cards, 16 of them to a proxy and
HX-0002 to qualitative, and corrects what PMP-0003 and AHU-0011 say about other cards, the script
reproduced every committed lock on base `e52ba7a8`. On the branch the `base` requests of these 19
rules moved, on `c` alone. Their 19 envelopes and the registry digest moved with them. Every other
request is byte-identical, and so are all 165 answer bodies and the provided controls (the baseline
answer digest is still `91f12e39`).

For #509, which gives HP-0002 and TOWER-0003 a cleaning rule for a drop of the status flag, says on
these two, AHU-0004 and FCU-0001 what a host does with the first reading, late readings and two of one time, and
says on all eight rules that count when a value sent only on a change counts as read, the script
reproduced every committed lock on base `e5a523be`. On the branch the `base` requests of these eight
rules moved, on `c` alone. Their 8 envelopes and the registry digest moved with them. Every other
request is byte-identical, and so are all 165 answer bodies and the provided controls (the baseline
answer digest is still `91f12e39`).

For #514 and #515, which correct on 39 cards what they say about their confidence, lower the
confidence of HW-0002 and SYS-0003 to MEDIUM and change the emissions method of ERV-0002 to
qualitative, the script reproduced every committed lock on base `1e271bcd`. On the branch the `base`
requests of these 39 rules moved, on `c` alone, and so did the 14 site scenarios on AHU-0031, the
four on HW-0003 and the two on VAV-0005, which cite their cards. The 59 envelopes and the registry
digest moved with them. Every other request is byte-identical, and so are all 165 answer bodies and
the provided controls (the baseline answer digest is still `91f12e39`).

For #505, which gives CHW-0004 the result of a new simulation run in place of the old one, the script
reproduced every committed lock on base `3b1ed7a3`. On the branch the `base` request of this rule
moved, on `c` alone. Its envelope and the registry digest moved with it. Every other request is
byte-identical, and so are all 165 answer bodies and the provided controls (the baseline answer
digest is still `91f12e39`).

For #513, which has the host make a frame on every sample instant and one for each reading on the
eight rules that count, and says on all eight what a host does with late readings, readings of one
time and values sent only on a change, the script reproduced every committed lock on base
`7b6126ee`. On the branch the `base` requests of these eight rules moved, on `c` alone. Their 8
envelopes and the registry digest moved with them. Every other request is byte-identical, and so are
all 165 answer bodies and the provided controls (the baseline answer digest is still `91f12e39`).

For #523, which changes the confidence of 18 cards to MEDIUM, gives 17 more a reason that is about
the alarm, has ERV-0002 say when an outdoor sensor that reads too warm gives the alarm, and takes a
comparison with AHU-0019 out of AHU-0035, the script reproduced every committed lock on base
`95076e1a`. On the branch the `base` requests of these 37 rules moved, on `c` alone. Their 37
envelopes and the registry digest moved with them. Every other request is byte-identical, and so are
all 165 answer bodies and the provided controls (the baseline answer digest is still `91f12e39`).

For #539, which changes the confidence of VAV-0001, AHU-0016 and FCU-0007 to MEDIUM, has FCU-0007
say that a missing log of commissioning tests does not block the rule, and corrects how VAV-0006
quotes a playbook step, the script reproduced every committed lock on base `2cb1263d`. On the branch
the `base` requests of these four rules moved, on `c` alone. Their 4 envelopes and the registry
digest moved with them. Every other request is byte-identical, and so are all 165 answer bodies and
the provided controls (the baseline answer digest is still `91f12e39`).

For #533, which says on the eight rules that count when a notification explains a read, which time an
answer without a time takes and when it is late, the script reproduced every committed lock on base
`81c989c2`. On the branch the `base` requests of these eight rules moved, on `c` alone. Their 8
envelopes and the registry digest moved with them. Every other request is byte-identical, and so are
all 165 answer bodies and the provided controls (the baseline answer digest is still `91f12e39`).

For #542, which takes 20% of design airflow as Guideline 36's minimum out of the Deviations of
VAV-0001 and names the codes that have it as an upper limit, the script reproduced every committed
lock on base `66da24eb`. On the branch the `base` request of this rule moved, on `c` alone. Its
envelope and the registry digest moved with it. Every other request is byte-identical, and so are
all 165 answer bodies and the provided controls (the baseline answer digest is still `91f12e39`).

For #529, which gives CHW-0004 and HW-0004 the results of new simulation runs and CHW-0004 a load
floor for pumps that start in stages, the script reproduced every committed lock on base `b10add2a`.
On the branch the `base` requests of these two rules moved, on `c` alone. Their 2 envelopes and the
registry digest moved with them. Every other request is byte-identical, and so are all 165 answer
bodies and the provided controls (the baseline answer digest is still `91f12e39`).

For #534, which says on CHW-0002, CHW-0003, HW-0006, HW-0008, SYS-0009, SYS-0010, VAV-0007, VAV-0008
and VAV-0009 which frames a host makes, and on these and the eight rules that count when a common
zero of time matters, `python3 tools/update_digests.py` compared the branch with base `b13e9943`. The
`base` requests of these 17 rules moved, on `c` alone. Their 17 envelopes and the registry digest
moved with them. Every other request is byte-identical, and so are all 165 answer bodies and the
provided controls (the baseline answer digest is still `91f12e39`).

For #541, which says on the eight rules that count when a host may renew a subscription, what the
times of device clocks show and what can stay hidden, `python3 tools/update_digests.py` compared the
branch with base `b53f0e18`. The `base` requests of these eight rules moved, on `c` alone. Their 8
envelopes and the registry digest moved with them. Every other request is byte-identical, and so are
all 165 answer bodies and the provided controls (the baseline answer digest is still `91f12e39`).

For #555, which takes the simulation records off HW-0004, HW-0005 and PMP-0005 and says on AHU-0006
and AHU-0021 where the recorded failures come from, the script reproduced every committed lock on
base `c237ad85`. On the branch the `base` requests of these five rules moved, on `c` alone. Their 5
envelopes and the registry digest moved with them. Every other request is byte-identical, and so are
all 165 answer bodies and the provided controls (the baseline answer digest is still `91f12e39`).

## Re-freezes

A mapping review under
[Confirming point mappings](../../../../../docs/design/confirming-point-mappings.md)
moves answer bodies on purpose. Its author writes the new answers by hand,
from the worksheet and the exchange contract, and runs nothing that binds. An
independent reviewer clears the worksheet and the answers, and records their
digests on the issue, before anyone runs the binder on them.
`python3 tools/update_digests.py` does no part of this check. It compares the
answers with the digests that hold them alone, and stops when they differ. A
person enters those by hand: `BASELINE_ANSWERS_SHA256` and `SITE_ANSWERS_SHA256`
in `test_binding_evidence.py`, `RESULTS_SHA256` in `binding_private_provided.py`
and `DETACHED_ANSWERS_SHA256` in `test_binding_synthetic.py`. The digests of the
detached requests (`DETACHED_REQUESTS_SHA256`, there too) and of the three
commissioning texts (`commissioning.txt`, `damper-commissioning.txt` and
`provided-commissioning.txt`) are held the same way. The requests move
too, and are recorded under [Re-pins](#re-pins). The table has one row per use
whose form changed. #345 re-froze every request and moved no answer, so it has no row here.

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

For #363 the owner's decision on the issue replaced an input of RTU-0002. No mapping was reviewed
and no form of a use changed, so the table has no row for it. Key 121 (`C+`) left the rule and key
119 (`T?`) entered. The new row is the one that RTU-0003, RTU-0005 and RTU-0006 already had, copied
by hand before the binder ran on it. An independent reader then derived it without seeing it and
[cleared it on the issue](https://github.com/jscott3201/open-control-library/issues/363#issuecomment-8075180417),
after that run and not before it. The determinate uses go from 202 to 201 and the insufficient
ones from 173 to 174. No plan changes: RTU-0002 was not eligible before, because of key 127.

For #364 the [decision on the issue](https://github.com/jscott3201/open-control-library/issues/364#issuecomment-8076894817)
corrected the derivation of key 145, the sys row `Occupied_Mode_Status`. It is the hours when a space
is meant to be in use, which the site enters. No mapping was reviewed and no form of a use changed,
so the table has no row for it. The three uses, in SYS-0003, SYS-0004 and SYS-0008, copy the new
`computation` and an empty `inputs`: key 145 now takes the method `hours`. Key 173, the vav row of
the same name, is the schedule that sets a zone's mode. It keeps the method `schedule` with
`Occupancy_Command`, and VAV-0007, VAV-0008 and VAV-0009 keep their answers. The author had run the
pinned binder on a scratch copy before the decision, to measure what moves. The rows were then
written by hand from the corrected dictionary row, not from that output, and the pinned binder
agreed with all 165 answers after that. An independent reader then derived the three rows without
seeing them and
[cleared them on the issue](https://github.com/jscott3201/open-control-library/issues/364#issuecomment-8077552526),
after those runs and not before them. No decision, reason, lead, count or plan changes.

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
| 165 complete requests, as frozen | `67d1d9ce114a35d9f9e18d2565caa9399976faff535fff8704651db3b7dd21d4` |
| 165 private answer envelopes | `b630d2b9fbc506fb65f17ede9b30b6c9ab8bbf8d2f9c37dffede8068e1b1fcb5` |
| 42 provided controls | `8f249356a4c2ffe54fbfeccdb824bc1203256fd92878f3da0d2a28b8b92ea8f6` |
| Their 42 answers | `5f4fb6aabb8aa541f5887559156fa1c8759e6845cf951d814fe4d571ee525ca0` |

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
sort the 143 baseline and 22 site keys together by `(bundle, scenario)`
in UTF-8 order. Concatenate the corresponding encoded objects without
another delimiter or array wrapper, then SHA-256 the whole stream. The
answer stream includes schema, request digest and complete reviewed result.
The provided controls are concatenated in case order; the answer to a refused
request holds its digest and the detail.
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
