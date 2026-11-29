"""Standalone topology contract; no legacy entry points are involved."""

import io
import json
import math
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

import stl_topology as topology


ROOT = Path(__file__).resolve().parents[1]
A, B, C, D = (0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1)
TETRA = [(A, C, B), (A, B, D), (A, D, C), (B, C, D)]


def ascii_stl(faces, normal=(0, 0, 0)):
    lines = ["solid sample"]
    for face in faces:
        lines += ["facet normal " + " ".join(map(str, normal)), "outer loop"]
        lines += ["vertex " + " ".join(map(str, point)) for point in face]
        lines += ["endloop", "endfacet"]
    return ("\n".join(lines + ["endsolid different"]) + "\n").encode("ascii")


def binary_stl(faces, header=b"solid binary", normal=(0, 0, 0)):
    records = [struct.pack("<12fH", *normal, *(v for p in f for v in p), 65535) for f in faces]
    return header.ljust(80, b"\0") + struct.pack("<I", len(faces)) + b"".join(records)


class TopologyTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix="topology ")
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "input.stl"

    def analyze(self, data, unit="mm"):
        self.path.write_bytes(data)
        return topology.analyze_stl(self.path, unit=unit)

    def reject(self, data, unit="mm", reason=None):
        self.path.write_bytes(data)
        with self.assertRaises(topology.STLTopologyError) as caught:
            topology.analyze_stl(self.path, unit=unit)
        self.assertTrue(str(caught.exception))
        if reason:
            self.assertIn(reason, str(caught.exception))
        self.assertFalse(hasattr(caught.exception, "summary"))

    def test_all_four_fixture_fields_and_metadata(self):
        folder = ROOT / "fixtures/topology-design"
        expected = json.loads((folder / "expected.json").read_text())
        for name, counts in expected.items():
            with self.subTest(name=name):
                result = topology.analyze_stl(folder / name, unit="mm")
                metadata = dict(encoding="ascii", source_unit="mm", coordinate_unit="mm",
                                axis_frame="cad", identity_policy="exact_binary64_mm",
                                degeneracy_policy="binary64_cross_zero",
                                edge_closed_candidate=name == "closed-tetra.stl",
                                limitations=topology.LIMITATIONS)
                self.assertEqual(result.summary, {**counts, **metadata})
                self.assertEqual(len(result.vertices_mm), counts["vertices_unique"])
                self.assertEqual(sum(map(len, result.edge_facets.values())), 3 * counts["faces_for_edges"])
                self.assertEqual(len(result.degenerate_facets), counts["faces_degenerate"])
                points = [tuple(map(float, line.split()[1:])) for line in (folder / name).read_text().splitlines()
                          if line.strip().startswith("vertex ")]
                binary = self.analyze(binary_stl([points[i:i + 3] for i in range(0, len(points), 3)]))
                self.assertEqual(binary.summary, {**counts, **metadata, "encoding": "binary"})

    def test_ascii_binary_integer_parity_and_arbitrary_header(self):
        ascii_result = self.analyze(ascii_stl(TETRA)).summary
        for header in (b"solid binary", bytes(range(80))):
            binary_result = self.analyze(binary_stl(TETRA, header)).summary
            self.assertEqual(binary_result, {**ascii_result, "encoding": "binary"})

    def test_units_coordinate_limits_and_binary_precision(self):
        mm = self.analyze(ascii_stl(TETRA)).summary
        metres = [[tuple(x / 1000 for x in point) for point in face] for face in TETRA]
        self.assertEqual(self.analyze(ascii_stl(metres), "m").summary, {**mm, "source_unit": "m"})
        binary_m = self.analyze(binary_stl(metres), "m").summary
        self.assertNotEqual(binary_m["bbox_max_mm"], mm["bbox_max_mm"])
        for unit, bound in (("mm", 1e6), ("m", 1000)):
            self.assertEqual(self.analyze(ascii_stl([(A, (bound, 0, 0), C)]), unit).summary["bbox_max_mm"][0], 1e6)
            self.reject(ascii_stl([(A, (math.nextafter(bound, math.inf), 0, 0), C)]), unit, "coordinate")
        for unit in ("cm", "MM", "", None):
            self.reject(ascii_stl(TETRA), unit, "unit")

    def test_binary_coordinate_bounds_and_ignored_finite_normals(self):
        for unit, bound, outside in (("mm", 1e6, 1000000.0625), ("m", 1000, 1000.00006103515625)):
            for sign in (-1, 1):
                face = (A, (sign * bound, 0, 0), C)
                result = self.analyze(binary_stl([face], normal=(1e30, -1e30, 1)), unit)
                self.assertEqual(result.summary["faces_degenerate"], 0)
                self.reject(binary_stl([(A, (sign * outside, 0, 0), C)]), unit, "coordinate")
        self.reject(ascii_stl([(A, (1e308, 0, 0), C)]), "m", "coordinate")
        self.assertEqual(self.analyze(ascii_stl([(A, B, C)], normal=(1e308, -1e308, 0))).summary["faces_total"], 1)

    def test_signed_zero_exact_identity_and_nearby_vertices(self):
        face = (A, B, C)
        other = ((-0.0, 0.0, -0.0), B, C)
        result = self.analyze(ascii_stl([face, other]))
        self.assertEqual(result.summary["vertices_unique"], 3)
        self.assertEqual(result.summary["faces_duplicate_extra"], 1)
        self.assertTrue(all(math.copysign(1, x) == 1 for p in result.vertices_mm for x in p if x == 0))
        near = ((math.nextafter(0.0, 1.0), 0, 0), B, C)
        result = self.analyze(ascii_stl([face, near]))
        self.assertEqual(result.summary["vertices_unique"], 4)
        self.assertEqual(result.summary["faces_duplicate_extra"], 0)
        self.assertEqual(result.summary["edges_boundary"], 4)
        same = ascii_stl([face, face]).replace(b"vertex 1 0 0", b"vertex 1.00000000000000001 0 0")
        self.assertEqual(self.analyze(same).summary["vertices_unique"], 3)

    def test_duplicate_reverse_and_source_indices_are_not_deduplicated(self):
        face = (A, B, C)
        result = self.analyze(ascii_stl([face, (A, A, (9, 0, 0)), face[::-1], face]))
        s = result.summary
        self.assertEqual((s["faces_total"], s["faces_for_edges"], s["faces_degenerate"],
                          s["faces_duplicate_extra"], s["edges_nonmanifold"]), (4, 3, 1, 2, 3))
        self.assertEqual(result.degenerate_facets, (1,))
        self.assertEqual(list(result.duplicate_facets.values()), [(0, 2, 3)])
        self.assertEqual(list(result.edge_facets.values()), [(0, 2, 3)] * 3)
        self.assertEqual(s["bbox_max_mm"], [9, 1, 0])
        self.assertFalse(s["edge_closed_candidate"])
        double = self.analyze(ascii_stl([face, face[::-1]])).summary
        self.assertEqual(double["edges_two_faces"], 3)
        self.assertFalse(double["edge_closed_candidate"])

    def test_facet_order_and_winding_preserve_summary(self):
        original = self.analyze(ascii_stl(TETRA)).summary
        for faces in (TETRA[::-1], [f[::-1] for f in TETRA]):
            self.assertEqual(self.analyze(ascii_stl(faces)).summary, original)

    def test_vertex_touching_counterexample_remains_candidate_with_limits(self):
        negative = [tuple(tuple(-v for v in p) for p in face) for face in TETRA]
        s = self.analyze(ascii_stl(TETRA + negative)).summary
        self.assertEqual((s["vertices_unique"], s["faces_total"], s["edges_unique"], s["edges_two_faces"]), (7, 8, 12, 12))
        self.assertTrue(s["edge_closed_candidate"])
        self.assertIn("vertex-manifoldness", s["limitations"])

    def test_numerical_zero_underflow_and_cancellation(self):
        tiny = (A, (1e-200, 0, 0), (0, 1e-200, 0))
        # Exact determinant is nonzero: (x+u)*(x-u)-x*x = -u*u.
        x, u = 1e5, math.ulp(1e5)
        cancelled = (A, (x + u, x, 0), (x, x - u, 0))
        for face in (tiny, cancelled, (A, A, C), (A, B, (2, 0, 0))):
            with self.subTest(face=face):
                s = self.analyze(ascii_stl([face])).summary
                self.assertEqual((s["faces_degenerate"], s["edges_unique"]), (1, 0))
                self.assertFalse(s["edge_closed_candidate"])

    def test_ascii_accepted_number_and_whitespace_profile(self):
        data = ascii_stl([(A, B, C)]).upper().replace(b"VERTEX 1 0 0", b"VERTEX +1.E0 -.0 .0")
        for newline in (b"\n", b"\r\n", b"\r"):
            self.assertEqual(self.analyze(data.replace(b"\n", newline)).summary["faces_total"], 1)

    def test_ascii_malformed_or_unconsumed_input_rejected(self):
        good = ascii_stl([(A, B, C)])
        variants = [b"", b" \r\n", b"solid empty\nendsolid empty\n", b"\xef\xbb\xbf" + good,
                    good.replace(b"sample", b"\xff"), good + b"junk\n", good + good,
                    good.replace(b"endfacet", b""), good.replace(b"endloop", b"endfacet"),
                    good.replace(b"outer loop", b"outer loop comment"),
                    good.replace(b"vertex 0 0 0", b"vertex 0 0 0 0"),
                    good.replace(b"endloop", b"vertex 1 1 1\nendloop"),
                    good.replace(b"solid sample\n", b""), good.replace(b"endsolid different", b""),
                    good.replace(b"facet normal 0 0 0", b"facet normal 0 0"),
                    good.replace(b"vertex 1 0 0", b"vertex 0x1 0 0"),
                    good.replace(b"vertex 1 0 0", b"vertex 1_0 0 0"),
                    good.replace(b"\nouter loop\n", b" outer loop "),
                    good.replace(b"\nendfacet\n", b"\n;comment\nendfacet\n")]
        for data in variants:
            with self.subTest(data=data[:100]):
                self.reject(data)
        for value in (b"nan", b"NaN", b"inf", b"-Infinity", b"1e999"):
            for token in (b"normal 0", b"vertex 0"):
                self.reject(good.replace(token, token.rsplit(b" ", 1)[0] + b" " + value, 1))

    def test_binary_truncation_count_trailing_and_nonfinite(self):
        good = binary_stl(TETRA)
        variants = [good[:79], good[:83], good[:-1], good + b"\0",
                    good[:80] + struct.pack("<I", 3) + good[84:],
                    good[:80] + struct.pack("<I", 5) + good[84:], binary_stl([])]
        for offset in (84, 96, 108, 120):
            for value in (math.nan, math.inf, -math.inf):
                variants.append(good[:offset] + struct.pack("<f", value) + good[offset + 4:])
        for data in variants:
            with self.subTest(length=len(data)):
                self.reject(data)
        self.reject(binary_stl([(A, (1000001, 0, 0), C)]), reason="coordinate")

    def test_real_face_cap_both_encodings(self):
        self.assertEqual(topology.MAX_FACES, 100000)
        faces = [(A, B, C)] * topology.MAX_FACES
        for encode in (ascii_stl, binary_stl):
            with self.subTest(encoding=encode.__name__):
                self.assertEqual(self.analyze(encode(faces)).summary["faces_total"], topology.MAX_FACES)
                self.reject(encode(faces + [faces[0]]), reason="face")

    def test_real_byte_cap_and_bounded_file_read(self):
        self.assertEqual(topology.MAX_BYTES, 16777216)
        good = ascii_stl([(A, B, C)])
        exact = good + b" " * (topology.MAX_BYTES - len(good))
        self.assertEqual(self.analyze(exact).summary["faces_total"], 1)
        self.reject(exact + b" ", reason="byte")
        reads = []

        class TrackingStream(io.BytesIO):
            def read(self, size=-1):
                reads.append(size)
                if size < 0:
                    raise AssertionError("unbounded read")
                return super().read(size)

        stream = TrackingStream(exact + b"extra unread bytes")
        with patch.object(Path, "open", return_value=stream):
            with self.assertRaisesRegex(topology.STLTopologyError, "byte"):
                topology.analyze_stl(self.path, unit="mm")
        self.assertEqual(reads, [topology.MAX_BYTES + 1])


if __name__ == "__main__":
    unittest.main()
