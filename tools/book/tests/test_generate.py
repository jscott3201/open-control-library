import tempfile
import unittest
from pathlib import Path

from tools.book import generate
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

    def test_fault_pages_link_aliases_to_zone_and_local_points_to_family(self):
        vav = self.render("VAV-0003")
        for name in ("zone_temp", "zone_temp_sp_htg", "zone_temp_sp_clg"):
            self.assertIn(f"[`{name}`](../../points/zone.md#{name})", vav)
        self.assertIn("[`rht_vlv_cmd`](../../points/vav.md#rht_vlv_cmd)", vav)

        system = self.render("SYS-0003")
        self.assertIn("[`occ_sensor`](../../points/zone.md#occ_sensor)", system)
        self.assertIn(
            "[`lighting_status`](../../points/sys.md#lighting_status)", system
        )
        self.assertIn("[`occ_scheduled`](../../points/sys.md#occ_scheduled)", system)

    def test_converted_fault_page_shows_the_receipt_stamp(self):
        page = self.render("AHU-0016")
        self.assertIn("**verified** — engine `0.9.0`", page)
        self.assertIn("[graph.oce](AHU-0016.oce)", page)
        self.assertIn("3/3 mutants caught", page)
        self.assertIn("vectors `spec:fnv1a128:", page)

    def test_point_pages_render_alias_links_without_duplicate_anchors(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            destination = Path(temporary_directory) / "points"
            pages = generate.build_points(self.corpus, destination)
            self.assertEqual(len(pages), 15)
            vav = (destination / "vav.md").read_text(encoding="utf-8")
            system = (destination / "sys.md").read_text(encoding="utf-8")
            zone = (destination / "zone.md").read_text(encoding="utf-8")

        self.assertIn("## Compatibility aliases", vav)
        self.assertIn(
            "[`zone_temp`](zone.md#zone_temp) → `points/zone.points.json#zone_temp`",
            vav,
        )
        self.assertNotIn("\n## zone_temp {#zone_temp}\n", vav)
        self.assertIn("\n## zone_airflow {#zone_airflow}\n", vav)
        self.assertIn(
            "[`occ_sensor`](zone.md#occ_sensor) → `points/zone.points.json#occ_sensor`",
            system,
        )
        self.assertNotIn("\n## occ_sensor {#occ_sensor}\n", system)
        for name in ("zone_temp", "zone_temp_sp_htg", "zone_temp_sp_clg", "occ_sensor"):
            self.assertIn(f"\n## {name} {{#{name}}}\n", zone)


class RoutineBookGenerationTests(unittest.TestCase):
    def test_reference_cards_and_downloads_preserve_boundaries(self):
        with tempfile.TemporaryDirectory() as td:
            destination = Path(td) / "routines"
            pages = generate.build_routines(destination)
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
