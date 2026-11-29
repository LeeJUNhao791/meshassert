"""Bounded SVG projections and opt-in create-only CLI output."""

import importlib.util
import json
import math
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

from test_stl_topology import A, B, C, D, TETRA, ascii_stl
from topology_cli import topology_report


ROOT = Path(__file__).resolve().parents[1]
NS = {"s": "http://www.w3.org/2000/svg"}
CATEGORIES = ("boundary_edges", "nonmanifold_edges", "duplicate_facets", "degenerate_facets")


class TopologySVGTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix="topology svg ")
        self.addCleanup(directory.cleanup)
        self.cwd = Path(directory.name)
        self.path = self.cwd / "--part.stl"

    def report(self, faces):
        self.path.write_bytes(ascii_stl(faces))
        return topology_report(str(self.path), "mm")[1]

    def render(self, report):
        self.assertIsNotNone(importlib.util.find_spec("topology_svg"), "SVG renderer missing")
        from topology_svg import render_svg
        raw = render_svg(report)
        return raw, ET.fromstring(raw)

    def call(self, *extra):
        return subprocess.run([sys.executable, "-B", str(ROOT / "topology_cli.py"),
                               f"--stl={self.path}", "--stl-unit=mm", *extra],
                              cwd=self.cwd, capture_output=True)

    def test_valid_xml_deterministic_escaped_accessible_source_details(self):
        report = self.report(TETRA[:-1])
        report["file"] = 'part <&"\'\x01.stl'
        raw, svg = self.render(report)
        self.assertEqual(self.render(report)[0], raw)
        self.assertIn('part <&"\'\ufffd.stl', "".join(svg.itertext()))
        self.assertNotIn("\x01", raw)
        self.assertIn("&lt;", raw)
        self.assertIn("&amp;", raw)
        self.assertEqual(svg.attrib["role"], "img")
        self.assertTrue(svg.find("s:title", NS).text)
        self.assertTrue(svg.find("s:desc", NS).text)
        self.assertNotRegex(raw.lower(), r"<!doctype|<script|<image|href=|url\(")
        # Namespace is the only external-looking string, not a fetched resource.
        self.assertEqual(re.findall(r'https?://[^" ]+', raw), [NS["s"]])
        for panel in svg.findall(".//s:g[@data-projection]", NS):
            self.assertEqual(len(panel.findall("s:polyline[@data-category='boundary_edges']", NS)), 3)
            for shape in panel.findall("s:polyline[@data-category]", NS):
                title = shape.find("s:title", NS).text
                self.assertIn("vertices_mm=", title)
                self.assertIn("facet_indices=", title)
                self.assertIn("shown=1 total=1 truncated=false", title)

    def test_full_bounds_map_uniformly_with_cad_axes_not_diagnostic_bounds(self):
        report = self.report(TETRA[:-1] + [((100, 0, 0), (100, 0, 0), (100, 0, 0))])
        _, svg = self.render(report)
        panels = svg.findall(".//s:g[@data-projection]", NS)
        self.assertEqual([p.attrib["data-projection"] for p in panels], ["XY", "XZ", "YZ"])
        xy = panels[0]
        edge = xy.find("s:polyline[@data-category='boundary_edges']", NS)
        coords = [tuple(map(float, pair.split(","))) for pair in edge.attrib["points"].split()]
        # 1 mm spans 2.76px because full X span is 100mm; equal scale on Y.
        self.assertAlmostEqual(abs(coords[0][0] - coords[1][0]), 2.76, places=3)
        self.assertAlmostEqual(abs(coords[0][1] - coords[1][1]), 2.76, places=3)
        text = " ".join(svg.itertext())
        for label in ("CAD mm", "X", "Y", "Z", "100"):
            self.assertIn(label, text)

    def test_long_wide_source_name_is_bounded_and_accessible_without_hidden_elision(self):
        report = self.report(TETRA[:-1])
        report["file"] = "漢W" * 240 + "<&.stl"
        _, svg = self.render(report)
        self.assertIn(report["file"], svg.find("s:title", NS).text)
        source_lines = svg.findall(".//s:text[@data-source='true']", NS)
        self.assertEqual(len(source_lines), 3)
        self.assertTrue(all(len(line.text) <= 72 for line in source_lines))
        self.assertTrue(source_lines[-1].text.endswith("…"))

    def test_all_categories_distinct_with_group_and_source_truncation(self):
        disjoint = [((i * 3, 0, 0), (i * 3 + 1, 0, 0), (i * 3, 1, 0)) for i in range(25)]
        report = self.report(disjoint * 21 + [(A, A, D)] * 25 + [(B, C, (0, -1, 0))])
        raw, svg = self.render(report)
        colors = set()
        for category in CATEGORIES:
            group = report["diagnostics"][category]
            self.assertIn(f'{category}: shown={len(group["items"])} total={group["total"]} '
                          f'truncated={str(group["truncated"]).lower()}', " ".join(svg.itertext()))
            shapes = svg.findall(f".//s:polyline[@data-category='{category}']", NS)
            self.assertEqual(len(shapes), 3 * len(group["items"]))
            colors.add(shapes[0].attrib["stroke"])
        self.assertEqual(len(colors), 4)
        self.assertIn("shown=20 total=21 truncated=true", raw)
        self.assertIn("facet_index=525", raw)

    def test_zero_extent_tiny_and_maximum_bounds_keep_pixels_finite_and_in_frame(self):
        cases = [[(A, A, A)], [(A, A, B)],
                 [((0, 0, 0), (5e-324, 0, 0), (0, 5e-324, 0))],
                 [((-1e6, -1e6, -1e6), (1e6, 1e6, 1e6), (0, 0, 0))]]
        for faces in cases:
            with self.subTest(faces=faces):
                _, svg = self.render(self.report(faces))
                for panel in svg.findall(".//s:g[@data-projection]", NS):
                    for shape in panel.findall("s:polyline[@data-category]", NS):
                        for pair in shape.attrib["points"].split():
                            x, y = map(float, pair.split(","))
                            self.assertTrue(math.isfinite(x) and math.isfinite(y))
                            self.assertTrue(42 <= x <= 318, (x, y))
                            self.assertTrue(62 <= y <= 338, (x, y))
                if faces == [(A, A, A)]:
                    for shape in svg.findall(".//s:polyline[@data-category]", NS):
                        self.assertEqual(set(shape.attrib["points"].split()), {"180.000,200.000"})

    def test_candidate_and_invalid_renderer_contract(self):
        _, svg = self.render(self.report(TETRA))
        self.assertFalse(svg.findall(".//s:polyline[@data-category]", NS))
        text = " ".join(svg.itertext())
        self.assertIn("edge_closed_candidate", text)
        self.assertIn("not a manifold or watertight certificate", text)
        self.assertIn("not the full mesh", text)
        from topology_svg import render_svg
        with self.assertRaises(ValueError):
            render_svg({"status": "invalid", "error": "broken"})

    def test_cli_opt_in_keeps_json_bytes_and_status_and_inputs(self):
        for faces, code in ((TETRA, 0), (TETRA[:-1], 1)):
            self.path.write_bytes(ascii_stl(faces))
            before = self.path.read_bytes()
            baseline = self.call()
            output = self.cwd / f"report {code}.svg"
            result = self.call(f"--svg={output}")
            self.assertEqual(result.returncode, code, result.stderr)
            self.assertEqual(result.stdout, baseline.stdout)
            self.assertFalse(result.stderr)
            ET.fromstring(output.read_bytes())
            self.assertEqual(self.path.read_bytes(), before)

    def test_cli_exclusive_create_collision_missing_parent_and_invalid_input(self):
        self.path.write_bytes(ascii_stl(TETRA[:-1]))
        occupied = self.cwd / "occupied.svg"
        occupied.write_bytes(b"keep this")
        for output in (occupied, self.path, self.cwd, self.cwd / "missing" / "a.svg"):
            with self.subTest(output=output):
                result = self.call(f"--svg={output}")
                self.assertEqual(result.returncode, 2)
                self.assertFalse(result.stdout)
                self.assertIn(b"SVG output error:", result.stderr)
        self.assertEqual(occupied.read_bytes(), b"keep this")
        self.path.write_bytes(b"invalid")
        output = self.cwd / "invalid.svg"
        result = self.call(f"--svg={output}")
        self.assertEqual((result.returncode, json.loads(result.stdout)["status"]), (2, "invalid"))
        self.assertFalse(result.stderr)
        self.assertFalse(output.exists())
        self.assertEqual(self.call("--svg").returncode, 2)

    def test_demo_reproduces_committed_svgs_and_refuses_overwrite(self):
        script = ROOT / "fixtures/topology-design/render_demo.py"
        self.assertTrue(script.is_file(), "reproducible demo missing")
        output = self.cwd / "demo"
        result = subprocess.run([sys.executable, "-B", str(script), str(output)],
                                cwd=self.cwd, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        for name in ("broken.svg", "fixed.svg"):
            self.assertEqual((output / name).read_bytes(), (ROOT / "docs/assets/topology" / name).read_bytes())
        repeat = subprocess.run([sys.executable, "-B", str(script), str(output)], capture_output=True)
        self.assertNotEqual(repeat.returncode, 0)


if __name__ == "__main__":
    unittest.main()
