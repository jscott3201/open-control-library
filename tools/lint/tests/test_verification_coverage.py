"""Every registered fault and routine must reach pinned oce exactly once."""

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import call, patch

import yaml

from tools.lint import verification_coverage as coverage
from tools.lint.tests.test_vector_receipt import REQUIRED_NAMES, reader_knows, renamed


class CoverageTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.defaults = {"test": {}}
        catalog = patch.object(coverage, "catalog_defaults", return_value=self.defaults)
        catalog.start()
        self.addCleanup(catalog.stop)
        limits = patch.object(coverage, "verify_limits", return_value=([], []))
        self.limits = limits.start()
        self.addCleanup(limits.stop)
        self.fault = Path("faults/ahu/AHU-0016")
        self.routine = Path("routines/g36/zone-state")
        for directory in (self.fault, self.routine):
            (self.root / directory).mkdir(parents=True)
        (self.root / "registry.json").write_text(json.dumps({"bundles": [
            {"kind": "fault", "id": "AHU-0016", "path": str(self.fault), "status": "verified"},
            {"kind": "routine", "id": "zone-state", "path": str(self.routine), "status": "reference"},
        ]}))
        (self.root / self.fault / "graph.oce").touch()
        self.marker = self.root / self.routine / "graph.oce"
        self.marker.touch()

    def test_both_kinds_replay_without_inherited_results(self):
        with patch.object(coverage, "verify_bundle", return_value=(2, 1)) as replay:
            coverage.verify(self.root)
        self.assertEqual(
            replay.call_args_list,
            [
                call(
                    self.root / coverage.OCE,
                    self.root / self.fault,
                    "verified",
                    self.defaults,
                ),
                call(
                    self.root / coverage.OCE,
                    self.root / self.routine,
                    "reference",
                    None,
                ),
            ],
        )
        self.assertIn(
            "4 scenarios passed, 2 mutants caught",
            (self.root / "target/gate/verification-coverage.txt").read_text(),
        )

    def test_divisors_at_their_smallest_value_are_checked_after_the_bundles(self):
        report = self.root / "target/gate/verification-coverage.txt"
        self.limits.return_value = (["AHU-0016 detail", "limits total"], [])
        with patch.object(coverage, "verify_bundle", return_value=(2, 1)):
            coverage.verify(self.root)
        self.limits.assert_called_once_with(self.root, self.root / coverage.OCE, [self.fault])
        self.assertEqual(report.read_text().splitlines()[1:], ["limits total"])
        self.limits.return_value = ([], ["AHU-0016: does not reach the division (X-4)"])
        with (
            patch.object(coverage, "verify_bundle", return_value=(2, 1)),
            self.assertRaisesRegex(ValueError, "does not reach the division"),
        ):
            coverage.verify(self.root)
        self.assertFalse(report.exists())

    def test_inherited_log_cannot_cover_a_missing_registered_graph(self):
        self.marker.unlink()
        (self.root / "target/gate").mkdir(parents=True)
        (self.root / "target/gate/verify-all.log").write_text(
            f"{self.routine}\nall scenarios passed\n"
        )
        with (
            patch.object(coverage, "verify_bundle", return_value=(1, 1)),
            self.assertRaisesRegex(
                ValueError, "routines/g36/zone-state: missing graph.oce"
            ),
        ):
            coverage.verify(self.root)

    def test_deep_unregistered_fault_and_non_g36_routine_are_refused(self):
        for orphan in ("faults/ahu/nested/orphan", "routines/other/orphan"):
            directory = self.root / orphan
            directory.mkdir(parents=True)
            (directory / "graph.oce").touch()
        with (
            patch.object(coverage, "verify_bundle", return_value=(1, 1)),
            self.assertRaises(ValueError) as failed,
        ):
            coverage.verify(self.root)
        self.assertEqual(
            str(failed.exception).splitlines(),
            [
                "faults/ahu/nested/orphan: unregistered bundle",
                "routines/other/orphan: unregistered bundle",
            ],
        )

    def test_failures_from_both_kinds_are_reported_without_stale_totals(self):
        report = self.root / "target/gate/verification-coverage.txt"
        report.parent.mkdir(parents=True)
        report.write_text("previous successful run\n")
        oce = self.root / coverage.OCE
        failures = [
            ValueError("bad stamp"),
            subprocess.CalledProcessError(2, [oce, "validate", "graph.oce"]),
        ]
        with (
            patch.object(coverage, "verify_bundle", side_effect=failures) as replay,
            self.assertRaises(ValueError) as failed,
        ):
            coverage.verify(self.root)
        self.assertEqual(
            replay.call_args_list,
            [
                call(oce, self.root / self.fault, "verified", self.defaults),
                call(oce, self.root / self.routine, "reference", None),
            ],
        )
        self.assertEqual(
            str(failed.exception).splitlines(),
            [
                f"{self.fault}: bad stamp",
                f"{self.routine}: oce validate exited with status 2",
            ],
        )
        self.assertFalse(report.exists())

    def test_duplicate_json_key_refuses_the_registry_before_replay(self):
        registry = self.root / "registry.json"
        registry.write_text(
            registry.read_text().replace('"status":', '"status": "draft", "status":')
        )
        with (
            patch.object(coverage, "verify_bundle") as replay,
            self.assertRaisesRegex(
                ValueError, "registry.json: duplicate object key 'status'"
            ),
        ):
            coverage.verify(self.root)
        replay.assert_not_called()

    def test_duplicate_row_cannot_share_a_replay(self):
        path = self.root / "registry.json"
        registry = json.loads(path.read_bytes())
        registry["bundles"] *= 2
        path.write_text(json.dumps(registry))
        with self.assertRaisesRegex(ValueError, "duplicate bundle"):
            coverage.verify(self.root)


class DefaultBindingTests(unittest.TestCase):
    member = "Buildings.Controls.OBC.CDL.Types.SimpleController.PI"

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.bundle = Path(temporary.name) / "member-probe"
        self.bundle.mkdir()
        root = coverage.NAMESPACE + "member_probe"
        # The parameter edges and values from pinned oce emit for a sequence with
        # `param threshold : Real = 1.0` and a PID binding SimpleController.PI.
        self.nodes = [
            {
                "@id": root,
                "@type": "S231:Block",
                "S231:hasParameter": [{"@id": root + ".threshold"}],
            },
            {
                "@id": root + ".threshold",
                "@type": "S231:Parameter",
                "S231:value": {
                    "@type": "http://www.w3.org/2001/XMLSchema#double",
                    "@value": "1.0",
                },
            },
            {
                "@id": root + ".pid",
                "@type": "http://example.org#Buildings.Controls.OBC.CDL.Reals.PID",
                "S231:hasParameter": [{"@id": root + ".pid.controllerType"}],
            },
            {
                "@id": root + ".pid.controllerType",
                "@type": "S231:Parameter",
                "S231:value": self.member,
            },
        ]
        catalog = {
            "classes": [
                {
                    "class_path": "CDL.Reals.PID",
                    "parameters": [
                        {
                            "name": "controllerType",
                            "enumeration": "CDL.Types.SimpleController",
                            "default": {"kind": "member", "value": "PI"},
                        }
                    ],
                }
            ]
        }
        with patch.object(
            coverage.subprocess, "check_output", return_value=json.dumps(catalog)
        ):
            self.defaults = coverage.catalog_defaults(Path("stand-in-oce"))

    def check(self, params):
        (self.bundle / "graph.cxf.jsonld").write_text(
            json.dumps({"@graph": self.nodes})
        )
        coverage.check_default_bindings(self.bundle, {"params": params}, self.defaults)

    def test_unnamed_member_default_is_refused(self):
        with self.assertRaisesRegex(
            ValueError, r"pid\.controllerType: class default.*G-10"
        ):
            self.check({})

    def test_card_named_member_default_passes(self):
        self.check(
            {"controller": {"cxf": "pid.controllerType", "default": self.member}}
        )

    def test_unnamed_nondefault_member_passes(self):
        self.nodes[-1]["S231:value"] = (
            "Buildings.Controls.OBC.CDL.Types.SimpleController.P"
        )
        self.check({})

    def test_sequence_parameter_needs_no_catalog_class(self):
        self.nodes = self.nodes[:2]
        self.check({})

    def test_missing_block_class_is_refused_even_if_binding_is_named(self):
        del self.defaults["CDL.Reals.PID"]
        with self.assertRaisesRegex(
            ValueError, r"pid: class 'CDL.Reals.PID' missing.*G-10"
        ):
            self.check(
                {"controller": {"cxf": "pid.controllerType", "default": self.member}}
            )


class VerifyBundleTests(unittest.TestCase):
    # The stand-in emits the unmodified, committed bytes for the source. Only the
    # temporary copy changes, so a comparison can't accidentally read its own result.
    original = coverage.ROOT / "faults/ahu/AHU-0016"
    oce = Path("stand-in-oce")

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.bundle = Path(temporary.name) / self.original.name
        shutil.copytree(self.original, self.bundle)
        self.card, self.body = coverage.read_card(self.bundle)
        self.fresh = (self.original / "receipt.json").read_bytes()
        self.receipt = json.loads(self.fresh)
        self.commands = []
        self.refused_command = None
        run = patch.object(coverage.subprocess, "run", side_effect=self.run_oce)
        self.addCleanup(run.stop)
        run.start()
        get_id = patch.object(
            coverage.subprocess,
            "check_output",
            return_value=self.receipt["content_id"] + "\n",
        )
        self.addCleanup(get_id.stop)
        self.get_id = get_id.start()

    def run_oce(self, args, *, cwd, check):
        binary, verb, *operands = args
        self.assertTrue(check)
        self.assertEqual((binary, cwd), (self.oce, self.bundle))
        self.commands.append((verb, operands))
        if verb == self.refused_command:
            raise subprocess.CalledProcessError(2, args)
        if verb == "emit":
            source, namespace, prefix, option, output = operands
            self.assertEqual(
                (namespace, prefix, option), ("--namespace", coverage.NAMESPACE, "-o")
            )
            shutil.copyfile(self.original / source.with_suffix(".cxf.jsonld"), output)
        elif verb == "verify":
            self.assertEqual(operands[-2], "--out")
            (operands[-1] / "receipt.json").write_bytes(self.fresh)
        elif verb not in ("fmt", "validate"):
            self.fail(f"Unexpected oce command: {verb}")

    def write_card(self):
        (self.bundle / "card.md").write_text(
            "---\n" + yaml.safe_dump(self.card) + "---\n" + self.body
        )

    def test_status_and_stamp_must_agree_before_running_oce(self):
        stamp = self.card["verified"]
        for registry, status, stamped in (
            ("draft", "verified", True),
            ("reference", "draft", False),
            ("verified", "verified", False),
            ("reference", "reference", False),
            ("draft", "draft", True),
        ):
            with self.subTest(registry=registry, status=status, stamped=stamped):
                self.card["status"] = status
                if stamped:
                    self.card["verified"] = stamp
                else:
                    self.card.pop("verified", None)
                self.write_card()
                with self.assertRaisesRegex(ValueError, "status or stamp presence"):
                    coverage.verify_bundle(self.oce, self.bundle, registry, None)
                self.assertEqual(self.commands, [])
                self.get_id.assert_not_called()

    def test_verified_and_draft_use_their_respective_verify_flags(self):
        sources = [Path("graph.oce")] + sorted(
            p.relative_to(self.original)
            for p in (self.original / "mutants").glob("*.oce")
        )
        for status in ("verified", "draft"):
            with self.subTest(status=status):
                if status == "draft":
                    self.card["status"] = status
                    del self.card["verified"]
                    self.write_card()
                    (self.bundle / "receipt.json").unlink()
                self.commands.clear()
                self.get_id.reset_mock()
                self.assertEqual(
                    coverage.verify_bundle(self.oce, self.bundle, status, None), (7, 3)
                )
                for verb, operands in (
                    ("fmt", [["--check", source] for source in sources]),
                    ("validate", [[source] for source in sources]),
                ):
                    self.assertEqual(
                        [args for cmd, args in self.commands if cmd == verb], operands
                    )
                verify_args = [
                    args[:-2] for cmd, args in self.commands if cmd == "verify"
                ]
                expected = ["vectors.json", "--subject", "graph.cxf.jsonld"]
                if status == "verified":
                    expected.append("--require-mutants-caught")
                    self.get_id.assert_called_once_with(
                        [self.oce, "id", "graph.cxf.jsonld"], cwd=self.bundle, text=True
                    )
                else:
                    self.get_id.assert_not_called()
                self.assertEqual(verify_args, [expected])

    def test_subject_mutant_and_receipt_must_match_bytes_not_just_json(self):
        for name, operation in (
            ("graph.cxf.jsonld", "emit"),
            ("mutants/no_persistence.cxf.jsonld", "emit"),
            ("receipt.json", "verify"),
        ):
            with self.subTest(name=name):
                path = self.bundle / name
                original = path.read_bytes()
                changed = original.replace(b" ", b"\t", 1)
                self.assertNotEqual(original, changed)
                self.assertEqual(json.loads(original), json.loads(changed))
                path.write_bytes(changed)
                with self.assertRaises(ValueError) as failed:
                    coverage.verify_bundle(self.oce, self.bundle, "verified", None)
                self.assertEqual(
                    str(failed.exception),
                    f"{name}: differs from oce {operation}; {coverage.UPDATE}",
                )
                path.write_bytes(original)

    def test_content_id_must_match_oce_id(self):
        self.get_id.return_value = "different-id\n"
        with self.assertRaisesRegex(
            ValueError, "verified.content_id differs from oce id"
        ):
            coverage.verify_bundle(self.oce, self.bundle, "verified", None)

    def test_unnamed_assignment_equal_to_a_catalog_default_is_refused(self):
        # Named threshold and delay parameters are allowed to equal their defaults.
        defaults = {
            "CDL.Reals.GreaterThreshold": {"t": {"kind": "real", "value": 5.0}},
            "CDL.Logical.TrueDelay": {
                "delayTime": {"kind": "required"},
                "delayOnInit": {"kind": "boolean", "value": False},
            },
        }
        coverage.check_default_bindings(self.bundle, self.card, defaults)
        defaults["CDL.Logical.TrueDelay"]["delayOnInit"]["value"] = True
        with self.assertRaisesRegex(ValueError, "persist.delayOnInit.*G-10"):
            coverage.verify_bundle(self.oce, self.bundle, "verified", defaults)

    def test_nonzero_oce_command_cannot_pass_a_bundle(self):
        for verb in ("fmt", "validate", "emit", "verify"):
            with self.subTest(verb=verb):
                self.refused_command = verb
                with self.assertRaises(subprocess.CalledProcessError) as failed:
                    coverage.verify_bundle(self.oce, self.bundle, "verified", None)
                self.assertEqual(failed.exception.cmd[1], verb)

    def test_a_renamed_member_is_changed_in_the_reader_alone(self):
        for status in ("verified", "draft"):
            if status == "draft":
                self.card["status"] = status
                del self.card["verified"]
                self.write_card()
            for name in REQUIRED_NAMES:
                with self.subTest(status=status, name=name):
                    self.fresh = json.dumps(renamed(self.receipt, name)).encode()
                    (self.bundle / "receipt.json").write_bytes(self.fresh)
                    with self.assertRaises(ValueError) as refused:
                        coverage.verify_bundle(self.oce, self.bundle, status, None)
                    self.assertEqual(
                        str(refused.exception),
                        "the receipt of oce verify does not have the shape of an oce/receipt/v1"
                        f" vector receipt: no member {name!r}",
                    )
                    with reader_knows(name):
                        self.assertEqual(
                            coverage.verify_bundle(self.oce, self.bundle, status, None), (7, 3)
                        )

    def test_remaining_stamp_fields_must_match_the_receipt(self):
        self.card["verified"]["spec_id"] += "x"
        self.write_card()
        with self.assertRaisesRegex(
            ValueError, "verified stamp differs from receipt.json"
        ):
            coverage.verify_bundle(self.oce, self.bundle, "verified", None)
