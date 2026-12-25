"""Source annotation and exchange controls that need no engine."""

import copy
import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from tools.lint.fault_bundle import read_card
from tools.lint.registry import read_rows
from tools.lint.tests.semantic_candidate import mixed_cases, rejected_description
from tools.lint.tests.semantic_exchange import (
    PROPERTY,
    bundles,
    check_cxf,
    check_wire,
    exchange,
    records,
)
from tools.lint.tests.semantic_expectations import ROOT, Subject, frozen
from tools.lint.tests.semantic_projection import check_report, evidence
from tools.semantic_records import (
    annotate,
    annotated_source,
    annotations,
    checked_points,
    fault_input,
    plain_source,
    record_suffix,
)


class SourceAnnotationTests(unittest.TestCase):
    def scratch_bundle(self, bundle):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        repo = Path(temporary.name)
        row = next(r for r in read_rows(ROOT) if r["id"] == bundle)
        directory = repo / row["path"]
        directory.mkdir(parents=True)
        for name in ("graph.oce", "graph.cxf.jsonld", "card.md"):
            source = ROOT / row["path"] / name
            (directory / name).write_bytes(source.read_bytes())
        (repo / "registry.json").write_text(json.dumps({"bundles": [row]}))
        return repo, directory, row

    def test_registry_identity_and_location_precede_generation(self):
        repo, directory, row = self.scratch_bundle("AHU-0023")
        corpus = checked_points(ROOT)
        self.assertIn(b"@record", annotated_source(directory, corpus, repo=repo))
        for field, other in [
            ("id", "AHU-0024"),
            ("kind", "routine"),
            ("equipment", "vav"),
            ("status", "draft"),
            ("verified", None),
        ]:
            changed = {**row, field: other}
            (repo / "registry.json").write_text(json.dumps({"bundles": [changed]}))
            with (
                self.subTest(field=field),
                self.assertRaisesRegex(ValueError, f"registry/card {field} mismatch"),
            ):
                annotated_source(directory, corpus, repo=repo)
        wrong = {**row, "path": "faults/ahu/AHU-0024"}
        with self.assertRaisesRegex(ValueError, "registry path mismatch"):
            annotated_source(directory, corpus, repo=repo, row=wrong)
        (repo / "registry.json").write_text(json.dumps({"bundles": [wrong]}))
        with self.assertRaisesRegex(ValueError, "exactly one registry path"):
            annotated_source(directory, corpus, repo=repo)

    def test_ineligible_status_even_when_registry_and_card_agree(self):
        corpus = checked_points(ROOT)
        for bundle, status in (
            ("AHU-0023", "draft"),
            ("G36-05-03-ZONE-STATE", "verified"),
        ):
            repo, directory, row = self.scratch_bundle(bundle)
            card = directory / "card.md"
            card.write_text(
                card.read_text().replace(
                    f"status: {row['status']}", f"status: {status}"
                )
            )
            row["status"] = status
            (repo / "registry.json").write_text(json.dumps({"bundles": [row]}))
            with (
                self.subTest(bundle=bundle),
                self.assertRaisesRegex(
                    ValueError, "stamped verified fault or reference routine"
                ),
            ):
                annotated_source(directory, corpus, repo=repo)

    def test_duplicate_yaml_evidence_is_not_last_value_wins(self):
        repo, directory, _ = self.scratch_bundle("AHU-0023")
        corpus = checked_points(ROOT)
        card = directory / "card.md"
        original = card.read_text()
        for key, prefix in (("status", "status:"), ("description", "    description:")):
            card.write_text(original.replace(prefix, prefix + " hidden\n" + prefix, 1))
            with (
                self.subTest(key=key),
                self.assertRaisesRegex(ValueError, "duplicate card key: " + key),
            ):
                annotated_source(directory, corpus, repo=repo)

    def test_tracked_source_must_match_without_repair(self):
        repo, directory, _ = self.scratch_bundle("AHU-0023")
        corpus = checked_points(ROOT)
        path = directory / "graph.oce"
        original = path.read_bytes()
        for changed, error in [
            (plain_source(original), "missing or stale"),
            (original.replace(b"OCE-Point", b"OCE-Stale", 1), "missing or stale"),
            (
                original.replace(b" @record(", b" @brick x @record(", 1),
                "unsupported declaration",
            ),
            (original + b" @record(x)\n", "expected unannotated"),
        ]:
            self.assertNotEqual(changed, original)
            path.write_bytes(changed)
            with self.subTest(error=error), self.assertRaisesRegex(ValueError, error):
                annotated_source(directory, corpus, repo=repo)
            self.assertEqual(path.read_bytes(), changed)
        path.write_bytes(original)
        mutants = directory / "mutants"
        mutants.mkdir()
        for tag in (b"@record(x)", b"@brick", b"@s223", b"@qudt", b"@haystack"):
            (mutants / "stale.oce").write_bytes(b"in x : Boolean " + tag + b"\n")
            with (
                self.subTest(tag=tag),
                self.assertRaisesRegex(ValueError, "annotated mutant"),
            ):
                annotated_source(directory, corpus, repo=repo)

    def test_only_expected_declarations_gain_records(self):
        counts = [0, 0, 0]
        for bundle, directory, text, expected in bundles():
            with self.subTest(bundle=bundle):
                self.assertEqual(text, (directory / "graph.oce").read_bytes())
                original = plain_source(text)
                pending = {(s.direction, s.iri.rsplit(".", 1)[1]): s for s in expected}
                for before, after in zip(
                    original.split(b"\n"), text.split(b"\n"), strict=True
                ):
                    if not before.startswith((b"in ", b"out ")):
                        self.assertEqual(after, before)
                        continue
                    side, name, _ = before.decode().split(" ", 2)
                    row = pending.pop((side, name))
                    # Spell the current inventory independently with the JSON codec.
                    suffix = "".join(
                        " @record("
                        + json.dumps(r, ensure_ascii=False, separators=(",", ":"))[1:-1]
                        + ")"
                        for r in row.records
                    )
                    self.assertEqual(after, before + suffix.encode(), row.key)
                    counts[1] += 1
                    counts[2] += len(row.records)
                self.assertFalse(pending)
                counts[0] += 1
        self.assertEqual(counts, [139, 660, 936])

    def test_no_implicit_repair_or_partial_coverage(self):
        directory = ROOT / "faults/ahu/AHU-0023"
        card, _ = read_card(directory)
        text = plain_source((directory / "graph.oce").read_bytes()).decode()
        source = annotations(directory, card, checked_points(ROOT))
        for change, error in [
            (text.replace("ahu_0023", "ahu_0024"), "wrong sequence"),
            (text.replace("out yFault", "in yFault"), "mismatched in yFault"),
            (text.replace("out yFault : Boolean", ""), "missing declarations"),
            (text + "out yFault : Boolean\n", "mismatched out yFault"),
            (text.replace("out yFault : Boolean", "out yFault : Real"), "mismatched"),
            (text + "in stale : Boolean @if x\n", "unsupported declaration"),
            (annotate(text, card["id"], source), "expected unannotated"),
        ]:
            with self.subTest(error=error), self.assertRaisesRegex(ValueError, error):
                annotate(change, card["id"], source)

    def test_source_drift_changes_evidence_without_a_fixture_lookup(self):
        corpus = checked_points(ROOT)
        point = corpus.resolve_bare(
            "points/vav.points.json", "Zone_Air_Temperature_Sensor"
        )
        self.assertEqual(point.path, "points/zone.points.json")
        point.record["label"] = "different evidence"
        point.record.pop("provisional")
        annotation = fault_input(corpus, "vav", point.name)
        claims = json.loads(annotation.records[0][3])
        self.assertEqual(claims["label"], "different evidence")
        self.assertNotIn("equipment", claims)
        self.assertNotIn("provisional", claims)
        point.record["provisional"] = 0
        with self.assertRaisesRegex(ValueError, "invalid provisional"):
            fault_input(corpus, "vav", point.name)
        point.record["provisional"] = True
        point.record["role"] = {"name": "wrong", "binds": "wrong"}
        with self.assertRaisesRegex(ValueError, "conflicting selectors"):
            fault_input(corpus, "vav", point.name)

    def test_refuse_unknown_schema_and_unmapped_connector(self):
        source = ROOT / "routines/g36/zones/thermal/zone-state"
        corpus = checked_points(ROOT)
        repo, scratch, _ = self.scratch_bundle("G36-05-03-ZONE-STATE")
        path = scratch / "interface.json"
        interface = json.loads((source / "interface.json").read_bytes())
        path.write_text(
            json.dumps({**interface, "schema": "cxf-library/routine-interface/v4"})
        )
        with self.assertRaisesRegex(ValueError, "unsupported routine interface"):
            annotated_source(scratch, corpus, repo=repo)
        interface["connectors"][0]["id"] = "unmapped"
        path.write_text(json.dumps(interface))
        with self.assertRaisesRegex(ValueError, "interface/graph input mismatch"):
            annotated_source(scratch, corpus, repo=repo)

    def test_opaque_controls_preserve_literal_backslashes(self):
        suffix = record_suffix(
            (("V", "1", "text/plain", 'é\\r\t\r\n"\x00\x7f\u0085\u202e'),)
        )
        self.assertEqual(
            suffix,
            r' @record("V","1","text/plain","é\\r\u0009\u000d\n\"\u0000\u007f\u0085\u202e")',
        )


class TransportTests(unittest.TestCase):
    def test_non_record_drift_on_first_author_emit_is_not_a_new_baseline(self):
        row = Subject(
            "A",
            "out",
            "urn:a.y",
            "Boolean",
            "card.md#y",
            (("V", "1", "text/plain", "x"),),
        )
        doc = {
            "@context": {"S231": "http://data.ashrae.org/S231#"},
            "@graph": [
                {
                    "@id": "urn:a",
                    "@type": "S231:Block",
                    "S231:hasInput": [],
                    "S231:hasOutput": [{"@id": "urn:a.y"}],
                    "S231:translationSoftwareVersion": "original",
                },
                {
                    "@id": "urn:a.y",
                    "@type": "S231:BooleanOutput",
                    "S231:isOfDataType": {"@id": "S231:Boolean"},
                    PROPERTY: '[{"language":"V","version":"1","format":"text/plain","payload":"x"}]',
                },
            ],
        }
        fresh = json.dumps(doc).encode()
        for changed in (fresh.replace(b"original", b"changed"), fresh + b"\n"):
            with (
                patch(
                    "tools.lint.tests.semantic_exchange.run",
                    side_effect=[b"text", fresh, b"imported", b"formatted", changed],
                ),
                self.assertRaisesRegex(ValueError, "fresh CXF differs"),
            ):
                exchange(Path("oce"), Path("runner"), b"text", [row])

    def test_unsupported_description_control_requires_one_valid_name(self):
        name = b'{\\"name\\":\\"yDayOk\\"}'
        for source in (b"", name + name):
            with self.assertRaisesRegex(ValueError, "exactly one yDayOk"):
                rejected_description(Path("oce"), source)
        with patch("tools.lint.tests.semantic_candidate.subprocess.run") as command:
            command.return_value.stdout = b'{"ok":true}'
            command.return_value.returncode = 0
            with self.assertRaisesRegex(ValueError, "did not refuse"):
                rejected_description(Path("oce"), name)
            self.assertEqual(
                command.call_args.kwargs["input"],
                b'{\\"name\\":\\"yDayOk\\",\\"description\\":\\"x\\"}',
            )

    def test_wire_provenance_cannot_be_replaced_by_matching_locals(self):
        row = Subject(
            "A", "in", "urn:a.x", "Boolean", "x", (("V", "1", "text/plain", "x"),)
        )
        declaration = {
            "name": "x",
            "type": "Boolean",
            "originSubject": {"direction": "in", "iri": "urn:a.x"},
            "records": [
                {
                    "language": "V",
                    "version": "1",
                    "format": "text/plain",
                    "payload": "x",
                }
            ],
        }
        wire = {"originRoot": "urn:a", "inputs": [declaration], "outputs": []}
        check_wire(json.dumps(wire).encode(), [row])
        for origin in (
            None,
            {"direction": "out", "iri": "urn:a.x"},
            {"direction": "in", "iri": "urn:other.x"},
        ):
            declaration["originSubject"] = origin
            with (
                self.subTest(origin=origin),
                self.assertRaisesRegex(ValueError, "wrong wire origin"),
            ):
                check_wire(json.dumps(wire).encode(), [row])

    def test_envelope_is_not_an_array_or_an_open_mapping(self):
        with self.assertRaisesRegex(TypeError, "string envelope"):
            records([])
        for invalid, error in [
            ("[]", "nonempty record array"),
            ('[{"payload":"first","payload":"last"}]', "duplicate key"),
            (
                '[{"language":"V","version":"1","format":"a/b","payload":1}]',
                "invalid record shape",
            ),
            (
                '[{"language":"V","version":"1","format":"a/b","payload":"x","more":true}]',
                "invalid record shape",
            ),
        ]:
            with (
                self.subTest(invalid=invalid),
                self.assertRaisesRegex(ValueError, error),
            ):
                records(invalid)

    def test_exact_placement_in_both_writer_shapes(self):
        row = Subject(
            "A",
            "out",
            "urn:a.y",
            "Boolean",
            "card.md#y",
            (("V", "1", "text/plain", " x "),),
        )
        value = '[{"language":"V","version":"1","format":"text/plain","payload":" x "}]'
        ref = {"@id": "urn:a.y"}
        for loaded in (False, True):
            root = {
                "@id": "urn:a",
                "@type": "S231:Block",
                "S231:hasInput": [],
                "S231:hasOutput": ref if loaded else [ref],
            }
            port = {
                **ref,
                "S231:isOfDataType": {"@id": "S231:Boolean"},
                PROPERTY: value,
            }
            if not loaded:
                port["@type"] = "S231:BooleanOutput"
            child = {"@id": "urn:a.child.y"}
            doc = {
                "@context": {"S231": "http://data.ashrae.org/S231#"},
                "@graph": [root, port, child],
            }

            def check(doc=doc, loaded=loaded):
                check_cxf(json.dumps(doc).encode(), [row], loaded=loaded)

            check()
            for target in (root, child, ref):
                target[PROPERTY] = value
                with self.assertRaisesRegex(ValueError, "outside root declarations"):
                    check()
                del target[PROPERTY]
            port[PROPERTY] = value.replace(" x ", "x")
            with self.assertRaisesRegex(ValueError, "record 0 payload mismatch"):
                check()
            del port[PROPERTY]
            with self.assertRaisesRegex(TypeError, "string envelope"):
                check()


class ProjectionTests(unittest.TestCase):
    def test_confirmations_disagreements_and_opaque_ordinals(self):
        for tuples, status, ordinal, disagreement in mixed_cases():
            subject = Subject("A", "in", "urn:a.x", "Boolean", "x", tuples)
            result = evidence(subject)
            label = result["fields"]["label"]
            self.assertEqual(label["status"], status)
            self.assertEqual(label["effective_ordinal"], ordinal)
            self.assertIs(label["conflict"], status == "disputed")
            self.assertIs(label["tentative_disagreement"], disagreement)
            self.assertEqual([s["ordinal"] for s in label["sources"]], [1, 2])
            self.assertEqual(
                [r["opaque"] for r in result["records"]], [True, False, False, True]
            )

    def test_disputed_or_omitted_evidence_cannot_be_silently_confirmed(self):
        row = next(s for s in frozen() if s.iri.endswith("ahu_0023.yFault"))
        declaration = {
            "direction": row.direction,
            "path": row.iri,
            "type": "Boolean",
            "evidence": evidence(row),
        }
        report = {
            "schema": "oce-report/1",
            "command": "doc",
            "root": row.root,
            "ok": True,
            "declarations": [declaration],
        }
        check_report(report, [row])
        for path, value in [
            (("fields", "name", "effective_ordinal"), 0),
            (("fields", "name", "sources", 0, "ordinal"), False),
            (("fields", "name", "sources", 0, "provisional"), False),
            (("fields", "name", "sources", 0, "claim", "value"), "yDayOk"),
            (("fields", "name", "conflict"), True),
            (("fields", "name", "tentative_disagreement"), True),
            (("records", 1, "opaque"), False),
            (("missing",), []),
        ]:
            changed = copy.deepcopy(report)
            node = changed["declarations"][0]["evidence"]
            for key in path[:-1]:
                node = node[key]
            node[path[-1]] = value
            with (
                self.subTest(path=path),
                self.assertRaisesRegex(ValueError, "projection mismatch"),
            ):
                check_report(changed, [row])
        with self.assertRaisesRegex(ValueError, "projection subject mismatch"):
            check_report(report, [replace(row, direction="in")])
