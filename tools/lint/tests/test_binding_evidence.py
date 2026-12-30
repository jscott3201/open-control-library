"""Cross-check independently written baselines against raw source declarations."""

import copy
import json
import unittest
from collections import Counter

import yaml

from tools.lint.tests.binding_index import (
    INDEX_SHA256,
    PIN_FILE,
    PIN_HASH,
    checked,
    pinned_equipment,
)
from tools.lint.tests.binding_literals import (
    BRICK,
    DATA,
    FIELDS,
    MODE,
    OCO,
    ROOT,
    SITE,
    UNIT,
    digest,
    encoded,
    read_json,
    root,
    unique,
)
from tools.lint.tests.binding_locks import dictionary_files, listing
from tools.lint.tests.binding_private import ANSWERS, result
from tools.lint.tests.binding_private_sites import (
    SITE_RESULTS,
    check_answers,
    frozen_answers,
)
from tools.lint.tests.binding_references import check_references
from tools.lint.tests.binding_requests import REQUESTS, request
from tools.lint.tests.binding_sites import (
    FAN_CASES,
    fan_site,
    frozen_requests,
    other_sites,
)

# `tools/update_digests.py --write` writes these when a card, a graph or a dictionary moves.
STALE = "stale digest: run python3 tools/update_digests.py --write"
AHU_0031_REQUEST_SHA256 = (
    "826ac0b4edc79534602e4ed2bacadd85aabc3aa615763b332b1d6a70d17e942f"
)
SITE_REQUESTS_SHA256 = (
    "0b09e123b85cad4f4fd1ba7217e4f6bd9447447002bcfbc746ab52ea9cca855b"
)
BASELINE_REQUESTS_SHA256 = (
    "01c2ad130dec1839cd4b250c9ed75ff55f1f1a61f8b0e719bbd11238754af082"
)
REGISTRY_SHA256 = "f20343ba87f85facef7854e356761795f8a4ebb01949c643d4f3ee351acc1e43"
DICTIONARY_LISTING_SHA256 = (
    "ce3c107a57769adf37d68c8f68298bd9cf4b15b89cbeba25e16b2fc9a202f621"
)
# Frozen: a person enters these under the fixture README's "Re-freezes". No command writes them.
BASELINE_ANSWERS_SHA256 = (
    "91f12e390225ac7a25c0bd369616347ad8a7c55b8b245f51a912f35cdfff11e0"
)
SITE_ANSWERS_SHA256 = "40c4e17e836adc29dde0d04a764bbd22080877b27a069ef98841a46b677584d4"
DAMPER_COMMISSIONING_SHA256 = (
    "386b4e926c0f1a64357eec3f10ec4c215ecfe1fc575543dac83f90db6dea8dae"
)


def compare(expected, actual):
    """Exact JSON types, order, multiplicity, plan, identities and witnesses."""
    for payload in (expected, actual):
        unique((r["input"], r) for r in payload["rows"])
    if encoded(expected) != encoded(actual):
        raise ValueError("binding result differs")


def facts(req):
    return unique(
        (row[0], row)
        for array in [req["triples"], *req["host"].values()]
        for row in array
    )


def evidence(test, row, flag):
    test.assertEqual([c[0] for c in row["claims"]], FIELDS)
    values = {}
    for field, source, ordinal, origins in row["claims"]:
        if not origins:
            test.assertIsNone(source)
            test.assertIsNone(ordinal)
            continue
        [(index, record, provisional, obj)] = origins
        test.assertIs(provisional, flag)
        test.assertEqual((index, record), (0, 0))
        test.assertEqual((source, ordinal), (0, 0) if flag is False else (None, None))
        if obj["kind"] == "text":
            test.assertEqual(set(obj), {"kind", "value"})
            values[field] = obj["value"]
        else:
            values[field] = obj
    return values


def check_dictionary(test, row, dictionary, point, use):
    def expand(ref):
        return dictionary["namespaces"][ref["ontology"]]["iri"] + ref["name"]

    values = evidence(test, row, point.get("provisional"))
    test.assertEqual(use[5], list(values))
    test.assertEqual(values.pop("class"), expand(point["class"]))
    if dictionary["equipment_class"]:
        test.assertEqual(values.pop("equipment"), expand(dictionary["equipment_class"]))
    test.assertEqual(values.pop("sourceUnit"), point["unit"])
    test.assertEqual(use[6][1], point["unit"])
    if point["qudt_unit"]:
        test.assertEqual(values.pop("unit"), UNIT + point["qudt_unit"])
        test.assertEqual(use[6][2], UNIT + point["qudt_unit"])
    if component := point["component"]:
        test.assertEqual(
            values.pop("selector"),
            {
                "kind": "component",
                "component": expand(component),
                "relation": component["relation"],
            },
        )
    if role := point.get("role"):
        test.assertEqual(values.pop("selector"), {"kind": "role", **role})
    if scope := point["belonging"]:
        test.assertEqual(values.pop("selector"), {"kind": "scope", "value": scope})
    if method := point.get("derivation"):
        claim = values.pop("derivation")
        test.assertEqual(claim["inputs"], [expand(ref) for ref in method["inputs"]])
        branch = "function" if method["function"] else "computation"
        test.assertEqual(claim["kind"], branch)
        test.assertEqual(
            claim[branch],
            expand(method[branch]) if branch == "function" else method[branch],
        )
    test.assertFalse(values)


class BindingEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = pinned_equipment()
        cls.requests = frozen_requests(cls.index)
        cls.envelopes = frozen_answers(cls.requests)

    def test_frozen_equipment_and_envelopes(self):
        pins = json.loads(checked(PIN_FILE, PIN_HASH))
        document = json.loads(self.index)
        self.assertEqual(document["brick_sha256"], pins["brick"]["sha256"])
        self.assertEqual(document["oco_sha256"], pins["oco"]["sha256"])
        self.assertEqual(len(self.index), 49390)
        self.assertEqual(len(document["edges"]), 442)
        self.assertEqual(len({c for c, _ in document["edges"]}), 369)
        self.assertEqual(len(self.requests), 165)
        self.assertEqual(
            digest(self.requests["AHU-0031", "base"]),
            AHU_0031_REQUEST_SHA256,
            STALE,
        )
        for key, raw in self.requests.items():
            envelope = json.loads(self.envelopes[key])
            self.assertEqual(envelope["schema"], "ocl/binding-answers/v1")
            self.assertEqual(envelope["request_sha256"], digest(raw))
            self.assertEqual(json.loads(raw)["index_sha256"], INDEX_SHA256)
            for row in json.loads(raw)["sources"]:
                # [id, path, sha256]: a source cites no commit (#284).
                self.assertEqual(len(row), 3, row)
                self.assertNotRegex(row[1], r"^[0-9a-f]{40}$")
                self.assertRegex(row[1], r"^[\w.-]+(/[\w.-]+)+$")
                self.assertRegex(row[2], r"^[0-9a-f]{64}$")
            bundle, case = key
            compare(
                result(bundle) if case == "base" else SITE_RESULTS[case],
                envelope["result"],
            )

    def test_frozen_bytes_cannot_be_rebound(self):
        key, other = ("AHU-0031", "base"), ("AHU-0031", "tie")
        altered = json.loads(self.index)
        altered["edges"].pop()
        for bad_index in (self.index.rstrip(), encoded(altered)):
            with self.assertRaisesRegex(ValueError, "equipment index digest"):
                frozen_requests(bad_index)
            req = json.loads(self.requests[key])
            req["index_sha256"] = digest(bad_index)
            with self.assertRaisesRegex(ValueError, "request index"):
                frozen_answers({**self.requests, key: encoded(req)})
        req = json.loads(self.requests[key])
        req["host"]["domains"][0][3][1] = "kPa"
        with self.assertRaisesRegex(ValueError, "frozen request digest"):
            frozen_answers({**self.requests, key: encoded(req)})
        with self.assertRaisesRegex(ValueError, "noncanonical request"):
            frozen_answers({**self.requests, key: self.requests[key] + b" "})
        with self.assertRaisesRegex(ValueError, "reassigned request"):
            frozen_answers({**self.requests, key: self.requests[other]})
        with self.assertRaisesRegex(ValueError, "reassigned answer"):
            check_answers(self.requests, {**self.envelopes, key: self.envelopes[other]})
        book = json.loads(self.envelopes[key])
        book["request_sha256"] = digest(self.requests[other])
        with self.assertRaisesRegex(ValueError, "answer request digest"):
            check_answers(self.requests, {**self.envelopes, key: encoded(book)})
        book = json.loads(self.envelopes[key])
        book["result"]["eligible"] = True
        with self.assertRaisesRegex(ValueError, "frozen envelope digest"):
            check_answers(self.requests, {**self.envelopes, key: encoded(book)})

    def test_separate_site_controls(self):
        sites = [fan_site(case) for case in FAN_CASES] + list(other_sites())
        self.assertEqual(len(sites), 22)
        self.assertEqual(sum(r["eligible"] for r in SITE_RESULTS.values()), 2)
        self.assertEqual(
            set(unique((s["scenario"], s) for s in sites)), set(SITE_RESULTS)
        )
        self.assertEqual(digest(encoded(sites)), SITE_REQUESTS_SHA256, STALE)
        self.assertEqual(digest(encoded(SITE_RESULTS)), SITE_ANSWERS_SHA256)
        counts = Counter()
        for site in sites:
            check_references(site)
            report = SITE_RESULTS[site["scenario"]]
            self.assertEqual(site["bundle"], report["bundle"])
            self.assertEqual(
                sorted(use[1] for use in site["host"]["uses"]),
                [r["input"] for r in report["rows"]],
            )
            known = set(facts(site)) | {
                "index:414",
                "index:168",
                "index:193",
                "index:360",
            }
            for row in report["rows"]:
                counts[row["decision"]] += 1
                self.assertEqual(row["facts"], sorted(set(row["facts"])))
                self.assertTrue(set(row["facts"]) <= known)
            self.assertEqual(
                report["eligible"],
                all(r["decision"] == "determinate" for r in report["rows"]),
            )
        self.assertEqual(
            counts,
            {"determinate": 39, "ambiguous": 2, "incompatible": 7, "insufficient": 26},
        )

    def test_damper_commissioning_only_in_controls(self):
        pins = read_json("routines/ontology/ontology-pins.json")
        self.assertEqual(pins["oco"]["repository"], "jscott3201/open-control-ontology")
        self.assertEqual(pins["oco"]["release"], "v0.1.0")
        self.assertEqual(
            pins["oco"]["commit"], "3fcde558b71e05a68a8fc29bbb829bd22198f3da"
        )
        brick = (ROOT / "target/ontology/Brick.ttl").read_bytes()
        self.assertEqual(digest(brick), pins["brick"]["sha256"])
        self.assertEqual(
            digest(brick),
            "f665c93e5426a66257a8f34173ceb87a4674b9b15286e0390a5a61cfb905f8a9",
        )
        # Pin the cited text in these verified bytes, without interpreting
        # other ontology fields or inferring a quantity from the site.
        definition = brick.split(b"\nbrick:Damper_Position_Sensor a owl:Class,", 1)[
            1
        ].split(b"\n\n", 1)[0]
        self.assertIn(
            b'skos:definition "Measures the current position of a damper in terms of the percent of fully open"@en',
            definition,
        )
        self.assertEqual(
            digest((DATA / "damper-commissioning.txt").read_bytes()),
            DAMPER_COMMISSIONING_SHA256,
        )
        baseline = request("VAV-0005")
        self.assertEqual([s[0] for s in baseline["sources"]], ["c", "d", "g"])
        self.assertIsNone(baseline["host"]["uses"][0][6][0])
        self.assertEqual(baseline["host"]["uses"][0][8], [])
        sites = {s["scenario"]: s for s in other_sites()}
        for scenario in ("zone-damper", "fan-damper"):
            req = sites[scenario]
            self.assertIn(
                [
                    "stroke",
                    "third_party/Brick.ttl",
                    "f665c93e5426a66257a8f34173ceb87a4674b9b15286e0390a5a61cfb905f8a9",
                ],
                req["sources"],
            )
            self.assertEqual(
                req["host"]["uses"][0][6:],
                [
                    ["dimensionless", "%", UNIT + "PERCENT", None],
                    ["c", "d", "g", "stroke"],
                    ["stroke"],
                    ["d"],
                ],
            )
            self.assertEqual(
                SITE_RESULTS[scenario]["rows"][0]["sources"], ["c", "d", "g", "stroke"]
            )
            self.assertEqual(req["host"]["domains"], baseline["host"]["domains"])

    def test_permutations_and_mutations(self):
        site = fan_site("foreign")
        original = digest(encoded(site))
        permuted = copy.deepcopy(site)
        permuted["triples"].reverse()
        for array in permuted["host"].values():
            array.reverse()
        self.assertNotEqual(original, digest(encoded(permuted)))
        self.assertEqual(facts(site), facts(permuted))
        for mutation in (
            lambda r: r["triples"][0].__setitem__(3, BRICK + "Pump"),
            lambda r: r["host"]["domains"][0][3].__setitem__(1, "kPa"),
            lambda r: r["host"]["uses"][0][5].remove("unit"),
            lambda r: r["host"]["uses"][0][9].clear(),
        ):
            changed = copy.deepcopy(site)
            mutation(changed)
            self.assertNotEqual(original, digest(encoded(changed)))
            self.assertNotEqual(facts(site), facts(changed))
        site["triples"].append(site["triples"][0])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            facts(site)

    def test_baseline_transcription_locks(self):
        self.assertEqual(
            digest(b"".join(encoded(request(b)) for b in sorted(REQUESTS))),
            BASELINE_REQUESTS_SHA256,
            STALE,
        )
        self.assertEqual(
            digest(b"".join(encoded(result(b)) for b in sorted(ANSWERS))),
            BASELINE_ANSWERS_SHA256,
        )

    def test_pinned_sources(self):
        self.assertEqual(
            digest((ROOT / "registry.json").read_bytes()), REGISTRY_SHA256, STALE
        )
        self.assertEqual(
            digest(listing(ROOT, dictionary_files(ROOT))),
            DICTIONARY_LISTING_SHA256,
            STALE,
        )
        for b in read_json("registry.json")["bundles"]:
            for f in b["files"]:
                if f["path"] in ("card.md", "graph.cxf.jsonld"):
                    self.assertEqual(
                        digest((ROOT / b["path"] / f["path"]).read_bytes()), f["sha256"]
                    )

    def test_all_required_uses(self):
        registry = unique((b["id"], b) for b in read_json("registry.json")["bundles"])
        self.assertEqual(set(registry), set(REQUESTS))
        self.assertEqual(set(registry), set(ANSWERS))
        dictionaries = {
            str(p.relative_to(ROOT)): read_json(p)
            for p in ROOT.glob("points/*.points.json")
        }
        for d in dictionaries.values():
            for key, ns in (("brick", BRICK), ("oco", OCO), ("unit", UNIT)):
                self.assertEqual(d["namespaces"][key]["iri"], ns)
        flags, outcomes, plans, imports = Counter(), Counter(), Counter(), Counter()
        definitions = set()
        for bundle, b in registry.items():
            with self.subTest(bundle=bundle):
                req = json.loads(self.requests[bundle, "base"])
                check_references(req)
                book = json.loads(self.envelopes[bundle, "base"])
                result = book["result"]
                directory = ROOT / b["path"]
                card = yaml.safe_load(
                    (directory / "card.md").read_text().split("---")[1]
                )
                self.assertEqual(card["id"], bundle)
                self.assertEqual(
                    card["status"],
                    {"fault": "verified", "routine": "reference"}[b["kind"]],
                )
                family = ""
                points, aliases, connectors = {}, {}, {}
                if b["kind"] == "fault":
                    family = f"points/{card['equipment']}.points.json"
                    visible = [family, *dictionaries[family]["imports"]]
                    points = unique(
                        (p["name"], (path, p))
                        for path in visible
                        for p in dictionaries[path]["points"]
                    )
                    names = card["points"]
                else:
                    interface = read_json(directory / "interface.json")
                    aliases = unique((x["id"], x) for x in interface["types"])
                    connectors = unique(
                        (x["id"], x)
                        for x in interface["connectors"]
                        if x["direction"] == "input"
                    )
                    names = list(connectors)
                paths = unique((root(bundle) + "." + name, name) for name in names)
                uses = unique((u[1], u) for u in req["host"]["uses"])
                records = unique((r["input"], r) for r in result["rows"])
                self.assertEqual(list(uses), list(paths))
                self.assertEqual(list(records), sorted(paths))
                self.assertEqual(req["root"], result["root"])
                nodes = unique(
                    (n["@id"], n)
                    for n in read_json(directory / "graph.cxf.jsonld")["@graph"]
                )
                self.assertCountEqual(
                    [ref["@id"] for ref in nodes[root(bundle)]["S231:hasInput"]],
                    paths.keys(),
                )
                ids = facts(req)
                src = unique((s[0], s[1]) for s in req["sources"])
                self.assertTrue(ids.keys().isdisjoint(src))
                self.assertEqual(
                    result["eligible"],
                    all(r["decision"] == "determinate" for r in records.values()),
                )
                plans[b["kind"], result["eligible"]] += 1
                for path, name in paths.items():
                    row, use, node = records[path], uses[path], nodes[path]
                    self.assertNotIn("urn:oce:io", node)
                    self.assertIn(use[0], row["facts"])
                    self.assertEqual(sorted(set(row["facts"])), row["facts"])
                    self.assertTrue(set(row["facts"]) <= ids.keys())
                    self.assertTrue(set(use[8] + use[9]) <= set(use[7]))
                    self.assertEqual(bool(use[6][0]), bool(use[8]))
                    self.assertEqual(bool(use[6][1]), bool(use[9]))
                    self.assertEqual(
                        row["sources"],
                        sorted(
                            {
                                s
                                for u in uses.values()
                                if u[0] in row["facts"]
                                for s in u[7]
                            }
                        ),
                    )
                    outcomes[b["kind"], row["decision"]] += 1
                    if b["kind"] == "fault":
                        source, point = points[name]
                        self.assertIn(source, [src[k] for k in use[7]])
                        definitions.add((source, name))
                        if source != family:
                            imports[card["equipment"], source] += 1
                        flags[point.get("provisional")] += 1
                        check_dictionary(self, row, dictionaries[source], point, use)
                        kind = {"real": "Real", "bool": "Boolean", "int": "Integer"}[
                            point["kind"]
                        ]
                        self.assertEqual(ids["d" + use[0][1:]][2]["kind"], kind)
                        self.assertNotIn("S231:unit", node)
                        self.assertNotIn("S231:quantity", node)
                    else:
                        connector = connectors[name]
                        self.assertEqual(connector["shape"], {"kind": "scalar"})
                        self.assertEqual(connector["presence"], {"kind": "always"})
                        dtype = connector["type"]
                        alias = aliases[dtype["type"]] if "type" in dtype else dtype
                        kind = alias.get("primitive", "integer").capitalize()
                        values = evidence(self, row, None)
                        self.assertEqual(
                            use[6][:2], [alias.get("quantity"), alias.get("unit")]
                        )
                        self.assertEqual(node.get("S231:unit"), alias.get("unit"))
                        self.assertEqual(
                            values,
                            {"sourceUnit": alias["unit"]} if "unit" in alias else {},
                        )
                        if kind == "Integer":
                            codes = card["integer_codes"][name]
                            self.assertEqual(use[6][3], MODE)
                            self.assertEqual(
                                MODE[1],
                                [
                                    [codes[m["id"]], m["id"], m["symbol"]]
                                    for m in alias["members"]
                                ],
                            )
                    self.assertEqual(node["S231:isOfDataType"]["@id"], "S231:" + kind)
        self.assertEqual(len(definitions), 179)
        self.assertEqual(flags, {False: 219, True: 137, None: 19})
        self.assertEqual(
            imports,
            {
                ("vav", "points/zone.points.json"): 7,
                ("sys", "points/zone.points.json"): 1,
            },
        )
        self.assertEqual(
            outcomes,
            {
                ("fault", "determinate"): 201,
                ("fault", "insufficient"): 174,
                ("routine", "insufficient"): 9,
            },
        )
        self.assertEqual(
            plans, {("fault", True): 45, ("fault", False): 96, ("routine", False): 2}
        )

    def test_exact_result_comparator(self):
        expected = json.loads(self.envelopes["AHU-0031", "base"])["result"]
        compare(expected, json.loads(encoded(expected)))

        def exchange_pressure_decisions(payload):
            # Same decision, flag, scale, reason, set of keys and row order.
            # Only the identity-to-evidence association changes.
            sensor, setpoint = payload["rows"][2:]
            sensor["input"], setpoint["input"] = setpoint["input"], sensor["input"]
            payload["rows"][2:] = [setpoint, sensor]

        for operation in (
            exchange_pressure_decisions,
            lambda a: a["rows"].pop(),
            lambda a: a["rows"].append(dict(a["rows"][0], input="urn:extra")),
            lambda a: a["rows"].append(a["rows"][0]),
            lambda a: a["rows"].reverse(),
            lambda a: a.update(eligible=True),
            lambda a: a.update(eligible=0),
            lambda a: a.update(bundle="AHU-0001"),
            lambda a: a.update(direction="out"),
            lambda a: a.update(scenario="tie"),
            lambda a: a.update(root="urn:wrong"),
            lambda a: a["rows"][0].update(input="urn:wrong"),
            lambda a: a["rows"][0].update(decision="ambiguous"),
            lambda a: a["rows"][0].update(selected=None),
            lambda a: a["rows"][0]["candidates"].append(SITE + "s"),
            lambda a: a["rows"][1]["leads"].clear(),
            lambda a: a["rows"][1]["reasons"].pop(),
            lambda a: a["rows"][1]["facts"].pop(),
            lambda a: a["rows"][1]["sources"].remove("d"),
            lambda a: a["rows"][0]["claims"][0].__setitem__(2, 1),
            lambda a: a["rows"][0]["claims"][0][3][0].__setitem__(2, 0),
            lambda a: a["rows"][0]["claims"][0][3][0][3].update(value=BRICK + "Point"),
        ):
            actual = copy.deepcopy(expected)
            operation(actual)
            with self.assertRaisesRegex(ValueError, "duplicate|result differs"):
                compare(expected, actual)
