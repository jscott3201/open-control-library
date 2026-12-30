import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from tools.book import generate, site_pages
from tools.point_resolution import load_point_corpus

PRODUCT_ROOT = Path(__file__).resolve().parents[3]


class FaultAliasTests(unittest.TestCase):
    def test_duplicate_redirect_is_refused(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            path = root / "tools/book/fault-aliases.json"
            path.parent.mkdir(parents=True)
            path.write_text('{"SYS-FC-100":"SYS-0009","SYS-FC-100":"SYS-0010"}')
            with self.assertRaisesRegex(
                ValueError, "duplicate object key 'SYS-FC-100'"
            ):
                generate.read_fault_aliases(root)


class DrawingSizeTests(unittest.TestCase):
    def test_a_drawing_gets_its_size_and_open_tags_take_no_time(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "diagram.svg"
            path.write_text('<svg viewBox="0 0 9 8" role="img"><g/></svg>', encoding="utf-8")
            self.assertEqual(generate.sized_svg(path), '<svg viewBox="0 0 9 8" role="img" width="9" height="8"><g/></svg>')
            path.write_text("<svg " * 60_000, encoding="utf-8")     # Many seconds, if each looks for its end in all of the text.
            start = time.process_time()
            generate.sized_svg(path)
            self.assertLess(time.process_time() - start, 1)


class TableTests(unittest.TestCase):
    """A `|` ended its cell, and the rest of the row was cut without a word."""

    def test_what_ends_a_cell_is_escaped(self):
        for value, cell in (
            ("Maximum |sat − mat| tolerated", r"Maximum \|sat − mat\| tolerated"),
            (r"already \|escaped\|", r"already \|escaped\|"),
            ("`a | b` in code", r"`a \| b` in code"),
            (r"`a \| b` in code", r"`a \| b` in code"),
            # Two backslashes are one that is shown, and leave the `|` as it is.
            (r"a \\| b", r"a \\\| b"),
            ("|", r"\|"),
            ("||", r"\|\|"),
            ("one\rtwo", "one two"),
            ("one\ntwo |x|\r\n  three\n", r"one two \|x\| three"),
            ("first\n\n| second |", r"first \| second \|"),
            ("  as it is ", "  as it is "),
            (6.0, "6.0"), (None, "None"), ("", ""),
        ):
            with self.subTest(value=value):
                self.assertEqual(generate.table_cell(value), cell)
                self.assertEqual(generate.table("| Name | Text |", [("x", value)], "a.md")[-1], f"| x | {cell} |")

    def test_a_row_that_does_not_fit_its_header_is_refused_with_its_page(self):
        self.assertEqual(generate.table("| | |", [("a", "b")], "a.md"), ["| | |", "|---|---|", "| a | b |"])
        for row in (("a", "b", "c"), ("a",)):
            with self.subTest(row=row), self.assertRaisesRegex(
                    site_pages.SiteError, rf"\Aa.md: a table row has {len(row)} cells, and its header has 2: \| a \|"):
                generate.table("| Name | Text |", [row], "a.md")

    def test_a_row_is_judged_as_it_is_written(self):
        """A value that is not escaped is found here, whatever wrote the cell."""
        for value, message in (("Maximum |sat − mat| tolerated", "has 4 cells"), (r"a \\| b", "has 3 cells"),
                               ("Maximum\n|sat| tolerated", "has 4 cells"), ("one\ntwo", "has a line break"),
                               ("one\rtwo", "has a line break")):
            with self.subTest(value=value), mock.patch.object(generate, "table_cell", str), \
                    self.assertRaisesRegex(site_pages.SiteError, f"a.md: a table row {message}"):
                generate.table("| Name | Text |", [("x", value)], "a.md")
        # Between two of its own bars, a row of a line break has the right number of cells.
        with mock.patch.object(generate, "table_cell", str), self.assertRaisesRegex(site_pages.SiteError, "has a line break"):
            generate.table("| A | B | C | D |", [("x", "Maximum\n|sat| tolerated")], "a.md")

    def test_a_long_value_takes_no_time(self):
        start = time.process_time()
        for one in ("|", "\\", "\n", " ", "\\|", " \n"):
            generate.table("| Name | Text |", [("x", one * 200_000)], "a.md")
        self.assertLess(time.process_time() - start, 10)

    def test_every_table_of_a_fault_page_shows_its_whole_text(self):
        """The rows of the parameters, of the scenarios and of the card's facts."""
        fault = PRODUCT_ROOT / "faults/rtu/RTU-0003"
        fm, body = generate.read_card(fault / "card.md")
        fm["category"] = "one | two"
        page = generate.render_fault_page("RTU-0003", fault, fm, body, set(), load_point_corpus(PRODUCT_ROOT))
        self.assertIn(r"Maximum \|sat − mat\| tolerated with no compressor and no heat running; covers combined "
                      "sensor accuracy plus fan heat |\n", page)
        self.assertIn(r"Threshold edge: \|sat − mat\| = 3.0 °C exactly while idle", page)
        self.assertIn("| **Category** | one \\| two |\n", page)


class RetiredIdTests(unittest.TestCase):
    def test_a_retired_id_keeps_a_page_that_links_its_successors(self):
        entry = {"id": "AHU-0002", "retired_in": "0.4.0", "successors": ["AHU-0001", "AHU-0003"]}
        book = generate.Book()
        table = generate.build_retired([entry], book)
        page = book.files["faults/ahu/AHU-0002.html"]
        self.assertIn('<a href="../ahu/AHU-0001.html">AHU-0001</a>', page)
        self.assertIn('<a href="../ahu/AHU-0003.html">AHU-0003</a>', page)
        self.assertEqual(
            table[-1],
            "| AHU-0002 | 0.4.0 | [AHU-0001](faults/ahu/AHU-0001.md), [AHU-0003](faults/ahu/AHU-0003.md) |",
        )


class GuideBookGenerationTests(unittest.TestCase):
    def render(self, bindings):
        with tempfile.TemporaryDirectory() as td:
            source = Path(td)
            book = generate.Book()
            (source / "bindings.md").write_text(bindings)
            (source / "replay.md").write_text("# Replay\n")
            (source / "routines.md").write_text("# Routines\n")
            registry = {
                "bundles": [
                    {"kind": "fault", "path": "faults/ahu/AHU-0016"},
                    {
                        "kind": "routine",
                        "path": "routines/g36/zones/thermal/zone-state",
                        "id": "G36-05-03-ZONE-STATE",
                    },
                ]
            }
            chapters = generate.build_guides(
                registry, [("simultaneous-hc", "Overlap")], source, book
            )
            return chapters, book.files["guides/bindings.md"]

    def test_guide_links_resolve_to_chapters_and_keep_fragments(self):
        chapters, page = self.render(
            "# Bind a point\n"
            "[Fault](../../faults/ahu/AHU-0016/card.md)\n"
            "[Zone](../../routines/g36/zones/thermal/zone-state/card.md)\n"
            "[Signals](../../points/ahu.points.json)\n"
            "[Overlap](../../playbooks/simultaneous-hc.md)\n"
            "[Schema](../../SCHEMA.md#identity)\n"
            "[Index](https://jscott3201.github.io/open-control-library/registry.html)\n"
            "[Next](replay.md)\n"
        )
        self.assertIn("- [Bind a point](guides/bindings.md)", chapters)
        self.assertIn("[Fault](../faults/ahu/AHU-0016.md)", page)
        self.assertIn("[Zone](../routines/G36-05-03-ZONE-STATE/index.md)", page)
        self.assertIn("[Signals](../points/ahu.md)", page)
        self.assertIn("[Overlap](../playbooks/simultaneous-hc.md)", page)
        self.assertIn("[Schema](../schema.md#identity)", page)
        self.assertIn("[Index](../registry.md)", page)
        self.assertIn("[Next](replay.md)", page)

    def test_unmapped_repository_links_name_the_guide_and_target(self):
        for path in ("playbooks/unknown.md", "faults/ahu/missing/card.md"):
            with self.subTest(path=path), self.assertRaises(ValueError) as error:
                self.render(f"# Bindings\n[Missing](../../{path}#details)")
            self.assertIn("bindings.md", str(error.exception))
            self.assertIn(path, str(error.exception))

    def test_guide_needs_a_first_line_title_for_the_sidebar(self):
        for text in ("", "#   \n", "## Subtitle", "\n# Title", "Title"):
            with (
                self.subTest(text=text),
                self.assertRaisesRegex(ValueError, "bindings.md: .*H1"),
            ):
                self.render(text)


class PointBookGenerationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.corpus = load_point_corpus(PRODUCT_ROOT).require_valid()

    def render(self, fault_id):
        family = fault_id.split("-")[0].lower()
        fault_dir = PRODUCT_ROOT / "faults" / family / fault_id
        frontmatter, body = generate.read_card(fault_dir / "card.md")
        return generate.render_fault_page(
            fault_id, fault_dir, frontmatter, body, {fault_id}, self.corpus
        )

    def test_fault_pages_link_imports_to_zone_and_local_points_to_family(self):
        vav = self.render("VAV-0003")
        for name in ("Zone_Air_Temperature_Sensor", "Heating_Zone_Air_Temperature_Setpoint", "Cooling_Zone_Air_Temperature_Setpoint"):
            self.assertIn(f"[`{name}`](../../points/zone.md#{name})", vav)
        self.assertIn("[`Valve_Position_Command__Reheat_Valve`](../../points/vav.md#Valve_Position_Command__Reheat_Valve)", vav)

        system = self.render("SYS-0003")
        self.assertIn("[`Occupancy_Sensor`](../../points/zone.md#Occupancy_Sensor) (`occ_sensor`)", system)
        self.assertIn(
            "[`On_Off_Status__Lighting_Equipment`](../../points/sys.md#On_Off_Status__Lighting_Equipment)", system
        )
        self.assertIn("[`Occupied_Mode_Status`](../../points/sys.md#Occupied_Mode_Status)", system)

    def test_converted_fault_page_shows_the_receipt_stamp(self):
        page = self.render("AHU-0016")
        self.assertIn("**verified** — engine `0.14.0`", page)
        self.assertIn("[graph.oce](AHU-0016.oce)", page)
        self.assertIn("3/3 mutants caught", page)
        self.assertIn("vectors `spec:fnv1a128:", page)

    def test_fault_pages_state_the_values_a_host_may_set(self):
        page = self.render("RTU-0007")
        self.assertIn("**Values a host may set:**\n\n- `min_baseline`: at least 0.1 K. A library choice", page)
        self.assertNotIn("Values a host may set", self.render("AHU-0016"))
        fault_dir = PRODUCT_ROOT / "faults/rtu/RTU-0007"
        frontmatter, body = generate.read_card(fault_dir / "card.md")
        frontmatter["params"] = {
            "both": {"default": 0.5, "unit": "1", "cxf": "a.k", "min": 0.1, "max": 0.9, "range_basis": "B."},
            "top": {"default": 1, "unit": "s", "cxf": "b.k", "max": 2, "range_basis": "T."},
            "free": {"default": 1, "unit": "s", "cxf": "c.k"},
        }
        page = generate.render_fault_page(
            "RTU-0007", fault_dir, frontmatter, body, {"RTU-0007"}, self.corpus
        )
        self.assertIn("- `both`: at least 0.1 and at most 0.9. B.\n- `top`: at most 2 s. T.\n\n", page)

    def test_point_pages_render_import_links_without_duplicate_anchors(self):
        book = generate.Book()
        pages = generate.build_points(self.corpus, book)
        self.assertEqual(len(pages), 15)
        ahu, tower, vav, system, zone = (book.files[f"points/{name}.md"] for name in ("ahu", "tower", "vav", "sys", "zone"))
        self.assertIn("**Computation:** `oco:MaximumValue`", ahu)
        self.assertIn("**Input classes:** `brick:Damper_Position_Sensor`", ahu)
        self.assertIn("Entering and leaving refer to the chiller condenser", tower)

        self.assertIn("## Imported points", vav)
        self.assertIn(
            "[`Zone_Air_Temperature_Sensor`](zone.md#Zone_Air_Temperature_Sensor) → `points/zone.points.json#Zone_Air_Temperature_Sensor`",
            vav,
        )
        self.assertNotIn("\n## Zone_Air_Temperature_Sensor {#Zone_Air_Temperature_Sensor}\n", vav)
        self.assertIn("\n## Supply_Air_Flow_Sensor {#Supply_Air_Flow_Sensor}\n", vav)
        self.assertIn(
            "[`Occupancy_Sensor`](zone.md#Occupancy_Sensor) → `points/zone.points.json#Occupancy_Sensor`",
            system,
        )
        self.assertNotIn("\n## Occupancy_Sensor {#Occupancy_Sensor}\n", system)
        for name in ("Zone_Air_Temperature_Sensor", "Heating_Zone_Air_Temperature_Setpoint", "Cooling_Zone_Air_Temperature_Setpoint", "Occupancy_Sensor"):
            self.assertIn(f"\n## {name} {{#{name}}}\n", zone)


class RoutineBookGenerationTests(unittest.TestCase):
    def test_reference_cards_and_downloads_preserve_boundaries(self):
        with tempfile.TemporaryDirectory() as td:
            book, destination = generate.Book(), Path(td) / "routines"
            pages = generate.build_routines(book)
            book.save(Path(td))
            self.assertEqual(len(pages), 2)
            index = (destination / "index.md").read_text()
            self.assertIn("not qualified deployments", index)
            self.assertIn("2021", index)
            for rid, name in pages:
                target = destination / rid
                page = (target / "index.md").read_text()
                self.assertIn("Reference only. No deployment qualification", page)
                self.assertIn("**Status** | reference", page)
                self.assertIn("1/1 mutants caught", page)
                self.assertIn("vectors `spec:fnv1a128:", page)
                self.assertIn("[graph.oce](graph.oce)", page)
                self.assertTrue((target / "graph.oce").is_file())
                self.assertIn("Typed boundary", page)
                self.assertIn("ASHRAE Guideline 36-2018", page)
                self.assertTrue((target / "graph.cxf.jsonld").is_file())
                self.assertTrue((target / "receipt.json").is_file())
                self.assertTrue(list((target / "mutants").glob("*.cxf.jsonld")))
                self.assertTrue((target / "vectors.json").is_file())
                self.assertTrue((target / "diagram.svg").is_file())
                self.assertNotIn("**Severity**", page)


if __name__ == "__main__":
    unittest.main()
