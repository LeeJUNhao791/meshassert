"""Public topology reports are bounded and separate from dimension verification."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from test_stl_topology import A, B, C, D, TETRA, ascii_stl, binary_stl
import stl_topology


ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "topology_cli.py"
CATEGORIES = ("boundary_edges", "nonmanifold_edges", "duplicate_facets", "degenerate_facets")


class TopologyCLITest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix="topology cli ")
        self.addCleanup(directory.cleanup)
        self.cwd = Path(directory.name)
        self.path = self.cwd / "--sample mesh.stl"

    def call(self, data=None, unit="mm", args=None):
        if data is not None:
            self.path.write_bytes(data)
        self.assertTrue(CLI.is_file(), "standalone topology CLI is missing")
        command = args if args is not None else [f"--stl={self.path.name}", f"--stl-unit={unit}"]
        result = subprocess.run([sys.executable, "-B", str(CLI), *command],
                                cwd=self.cwd, capture_output=True)
        self.assertFalse(result.stderr, result.stderr)
        return result.returncode, json.loads(result.stdout), result.stdout

    def test_closed_and_four_finding_categories_have_source_diagnostics(self):
        cases = (
            (TETRA, "edge_closed_candidate", (0, 0, 0, 0)),
            (TETRA[:-1], "findings", (3, 0, 0, 0)),
            (TETRA + [(A, B, (2, 2, 2))], "findings", (2, 1, 0, 0)),
            ([(A, B, C), (C, B, A)], "findings", (0, 0, 1, 0)),
            (TETRA + [(A, A, D)], "findings", (0, 0, 0, 1)),
        )
        for faces, status, totals in cases:
            with self.subTest(status=status, totals=totals):
                code, report, raw = self.call(ascii_stl(faces))
                self.assertEqual((code, report["status"]), (int(status == "findings"), status))
                self.assertEqual(report["file"], self.path.name)
                self.assertEqual(report["summary"], stl_topology.analyze_stl(self.path, unit="mm").summary)
                self.assertEqual(set(report["diagnostics"]), set(CATEGORIES))
                for category, total in zip(CATEGORIES, totals):
                    diagnostic = report["diagnostics"][category]
                    self.assertEqual(diagnostic["total"], total)
                    self.assertEqual(len(diagnostic["items"]), total)
                    self.assertFalse(diagnostic["truncated"])
                    for item in diagnostic["items"]:
                        points = [tuple(p) for p in item["vertices_mm"]]
                        if category == "degenerate_facets":
                            self.assertEqual(points, list(faces[item["facet_index"]]))
                        else:
                            self.assertEqual(item["facet_indices_total"], len(item["facet_indices"]))
                            self.assertFalse(item["facet_indices_truncated"])
                            for index in item["facet_indices"]:
                                self.assertTrue(set(points).issubset(faces[index]))
                self.assertEqual(self.call()[2], raw)

    def test_category_and_incident_facet_lists_are_bounded_and_deterministic(self):
        face = (A, B, C)
        code, report, raw = self.call(ascii_stl([face] * 101))
        self.assertEqual(code, 1)
        item = report["diagnostics"]["duplicate_facets"]["items"][0]
        self.assertEqual(item["facet_indices"], list(range(20)))
        self.assertEqual(item["facet_indices_total"], 101)
        self.assertTrue(item["facet_indices_truncated"])
        for item in report["diagnostics"]["nonmanifold_edges"]["items"]:
            self.assertEqual(item["facet_indices"], list(range(20)))
            self.assertEqual(item["facet_indices_total"], 101)
            self.assertTrue(item["facet_indices_truncated"])
        self.assertLess(len(raw), 6000)

        disjoint = [((i * 3, 0, 0), (i * 3 + 1, 0, 0), (i * 3, 1, 0)) for i in range(25)]
        degenerate = [(A, A, (i, 0, 0)) for i in range(25)]
        _, report, raw = self.call(ascii_stl(disjoint * 3 + degenerate))
        for category in ("nonmanifold_edges", "duplicate_facets", "degenerate_facets"):
            diagnostic = report["diagnostics"][category]
            self.assertEqual((diagnostic["total"], len(diagnostic["items"]), diagnostic["truncated"]),
                             (75 if category == "nonmanifold_edges" else 25, 20, True))
        self.assertEqual([x["facet_index"] for x in report["diagnostics"]["degenerate_facets"]["items"]],
                         list(range(75, 95)))
        self.assertEqual(self.call()[2], raw)
        _, report, _ = self.call(ascii_stl(disjoint))
        self.assertEqual(report["diagnostics"]["boundary_edges"]["total"], 75)
        self.assertEqual(len(report["diagnostics"]["boundary_edges"]["items"]), 20)
        self.assertTrue(report["diagnostics"]["boundary_edges"]["truncated"])

    def test_units_encodings_absolute_paths_and_inputs_are_read_only(self):
        baseline = None
        for unit in ("mm", "m"):
            faces = [[tuple(x / (1000 if unit == "m" else 1) for x in point) for point in face]
                     for face in TETRA]
            for encode in (ascii_stl, binary_stl):
                data = encode(faces)
                self.path.write_bytes(data)
                before = hashlib.sha256(data).hexdigest()
                code, report, _ = self.call(args=[f"--stl={self.path}", f"--stl-unit={unit}"])
                self.assertEqual(code, 0)
                self.assertEqual(hashlib.sha256(self.path.read_bytes()).hexdigest(), before)
                self.assertEqual(report["summary"]["source_unit"], unit)
                self.assertEqual(report["summary"]["coordinate_unit"], "mm")
                if encode is ascii_stl:
                    if baseline is None:
                        baseline = report["summary"]["spans_mm"]
                    self.assertEqual(report["summary"]["spans_mm"], baseline)

    def test_invalid_input_and_syntax_are_structured_without_partial_results(self):
        self.path.write_bytes(b"broken STL")
        variants = (None, [], ["--stl=missing.stl", "--stl-unit=mm"],
                    [f"--stl={self.cwd}", "--stl-unit=mm"],
                    [f"--stl={self.path}", "--stl-unit=cm"],
                    ["--stl-unit=mm"], [f"--stl={self.path}"],
                    [f"--stl={self.path}", "--stl-unit=mm", "--unknown"])
        for args in variants:
            with self.subTest(args=args):
                code, report, _ = self.call(args=args)
                self.assertEqual((code, report["status"]), (2, "invalid"))
                self.assertTrue(report["error"])
                self.assertNotIn("summary", report)
                self.assertNotIn("diagnostics", report)

    def test_caps_and_degenerate_only_input(self):
        for data in (b" " * (stl_topology.MAX_BYTES + 1), binary_stl([TETRA[0]] * 100001)):
            code, report, _ = self.call(data)
            self.assertEqual((code, report["status"]), (2, "invalid"))
            self.assertNotIn("summary", report)
        code, report, _ = self.call(ascii_stl([(A, A, B)]))
        self.assertEqual((code, report["status"]), (1, "findings"))
        self.assertFalse(report["summary"]["edge_closed_candidate"])

    def test_degenerate_core_retains_source_vertex_ids(self):
        self.path.write_bytes(ascii_stl([TETRA[0], (D, A, D), (A, B, (2, 0, 0))]))
        result = stl_topology.analyze_stl(self.path, unit="mm")
        self.assertTrue(hasattr(result, "degenerate_vertex_ids"), "source degenerate vertices are missing")
        points = [tuple(result.vertices_mm[i] for i in ids) for ids in result.degenerate_vertex_ids]
        self.assertEqual(points, [(D, A, D), (A, B, (2, 0, 0))])

    def test_help_exits_zero_without_analysis(self):
        self.assertTrue(CLI.is_file(), "standalone topology CLI is missing")
        result = subprocess.run([sys.executable, "-B", str(CLI), "--help"],
                                cwd=self.cwd, capture_output=True)
        self.assertEqual(result.returncode, 0)
        self.assertFalse(result.stderr)
        self.assertIn(b"--stl-unit", result.stdout)
