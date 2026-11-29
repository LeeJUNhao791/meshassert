# Bounded STL edge-incidence design and fixtures

Date: 2026-11-29. Status: design and offline experiment only; no released feature.
Source baseline: `0b5e43f14089f3b6d8fbafc9bc31a7dcdc7deeea`.

## Purpose and current behavior

Define the smallest useful STL topology screen: count boundary edges, edges
incident to more than two faces, numerically zero-area faces, and duplicate faces.
Supply tiny fixtures whose counts can be reproduced without dependencies.

Today `meshassert.py:aggregate` calls the bundled STL dimension CLI and GLB
dimension checker. `checkers/mesh-guard/measure.mjs:measureStl` streams vertices
into bounds; it does not retain face connectivity. Its binary reader requires
exactly `84 + 50 * count` bytes, including when the header starts with `solid`.
Its ASCII reader requires complete facet grammar and checks finite normals and
vertices. The adapter maps STL XYZ and GLB XZY into CAD-axis spans.
`server.py:meshassert_verify` exposes the existing CLI report unchanged.

This design does not edit, wrap, or replace those modules. The current dimension
contract, JSON reports, exit codes 0/1/2, MCP schema, tests, and claims stay as they
are. In particular, dimension `pass` does not imply any topology result.

## Choice and assumptions

| Approach | Tradeoff | Decision |
| --- | --- | --- |
| Exact coordinates plus face/edge counters | Small, deterministic; nearly coincident seams stay open | Choose for the first bounded screen |
| Weld vertices within a distance | Can heal export noise but also merge real gaps; needs unit-aware distance, clustering and tie rules | Defer |
| Full manifold/intersection/repair library | Broader checks and dependencies; much larger validation burden | Defer |

Inputs are local, static files. The caller supplies `mm` or `m`; STL carries no
reliable unit. Coordinates use the STL's CAD XYZ frame, without rotation,
recentering, or automatic scale inference. Multiple disconnected shells are
allowed and are not counted in this subset. No mesh is repaired or rewritten.

The offline experiment uses Python standard-library parsing and counters in a
separate validation directory. It is a prototype, not a new runtime dependency,
supported CLI, or public report schema. The fixture check below is deliberately
only a verifier for the four trusted ASCII samples.

## Proposed input profile, separate from current dimension support

Limits below are conservative design choices, not measured production capacity.
Reject the whole analysis rather than report partial counts when a limit or
syntax check fails. A future file reader must enforce the byte cap while reading
(at most cap + 1 bytes), not load an arbitrarily large file before checking it.
The offline in-memory experiment tests rejection after bytes have been supplied.

| Item | First profile |
| --- | --- |
| File size | At most 16 MiB (16,777,216 bytes) |
| Source triangles | 1 through 100,000, including degenerate and duplicate faces |
| Units | Explicit `mm` or `m`; multiply metres by 1000 exactly once |
| Coordinates after conversion | Finite, absolute value at most 1,000,000 mm on every component |
| Normal components | Must be finite; stored normal direction/magnitude is otherwise ignored |
| Binary STL | 80-byte arbitrary header, uint32 little-endian count, exactly count 50-byte records; finite float32 normals and vertices; 2 attribute bytes ignored |
| ASCII STL | One `solid` line, zero or more complete facet blocks, one final `endsolid`; at least one facet required; ASCII bytes only; LF/CRLF/CR whitespace accepted |

Choose binary only if the exact count/length relation holds. Otherwise require
the full ASCII grammar, with no unconsumed content. Binary that is truncated,
has a count mismatch, or contains trailing bytes must not yield partial counts.
For ASCII, keywords are case-insensitive; a facet is `facet normal nx ny nz`,
`outer loop`, exactly three `vertex x y z` entries, `endloop`, `endfacet`.
Each of those records occupies its own line; fields cannot span lines or share
a line with the next record. Empty lines, spaces and tabs are accepted.
Numbers allow signs, decimals and decimal exponents. Names on `solid` and
`endsolid` are uninterpreted and need not match. No BOM, comments, multiple solids,
Unicode names, polygon facets, archives, color interpretation, or dialect repair
is promised. ASCII `NaN`/`Inf` is outside the number grammar; exponent overflow
and nonfinite binary values are rejected. Empty solids are rejected.

This ASCII profile is intentionally narrower than the existing UTF-8 dimension
reader. It is not a proposal to narrow that reader. Supporting both encodings
within this bounded profile is not support for every STL producer/dialect.

## Identity, tolerance and numeric limits

1. Parse ASCII numbers to binary64; decode binary float32 values and promote to
   binary64. Convert the coordinates to millimetres before forming keys.
2. Merge vertices only when all three resulting components compare equal.
   `+0.0` and `-0.0` are equal and serialize as zero. Different decimal strings
   that round to the same float merge. Values differing by any representable
   amount remain distinct. There is no epsilon, rounding grid or proximity weld.
3. Each vertex receives an internal ID on its first occurrence. An undirected
   edge key is the sorted pair of IDs; a face key is the sorted triple.
   Sorting coordinate tuples is equivalent for the summary-only prototype.
4. Compute `cross(b - a, c - a)` in binary64 millimetre coordinates. A face is
   **numerically zero-area** if all three computed components equal zero.
   Repeated vertices and simple collinear triples satisfy this test. There is
   no near-degenerate aspect-ratio or area threshold in this subset.

The degeneracy predicate is a floating-point screen, not an exact geometric
proof. Very small products can underflow; nearly collinear subtraction can
cancel. The experiment deliberately demonstrates that a triangle with sides
`1e-200` mm is flagged zero-area after underflow although its real-number area
is positive. The coordinate cap bounds large intermediate products but cannot
remove tiny-number or cancellation errors. Consumers must see the predicate
name and the limit; robust predicates require separate design and tests.

Unit normalization is not precision restoration. A binary32 `0.001 m` can
convert to a different binary64 mm value than ASCII `1 mm`. Integer-coordinate
fixtures are used for ASCII/binary parity; that result does not imply parity for
all exports. Near-identical seams may remain open, and different textual
coordinates may collapse during float parsing. The existing dimension
`tolerance_mm` is never used as a weld distance or area threshold.

## Internal result and counting contract

This is a proposed internal data contract only. No field is added to the current
CLI or MCP report. A completed analysis includes its encoding, source unit,
`coordinate_unit: mm`, `axis_frame: cad`, and identity/degeneracy policy names.
The numeric summary uses the fields below; all counts are nonnegative integers.
Coordinate arrays are always ordered X, Y, Z and contain finite numbers.

| Field | Definition |
| --- | --- |
| `faces_total` | All completely parsed source facet records, including duplicates and degenerate faces |
| `faces_degenerate` | Facets satisfying the numerical zero-area predicate, counted once each |
| `faces_for_edges` | `faces_total - faces_degenerate`; duplicate nondegenerate records remain included |
| `faces_duplicate_extra` | For each unordered nondegenerate face key occurring k times, sum k - 1; opposite winding is also a duplicate |
| `vertices_unique` | Exact distinct vertex positions in **all** source facets, including degenerate ones |
| `edges_unique` | Distinct undirected edge keys from nondegenerate source facets only |
| `edges_boundary` | Those edges incident to exactly one nondegenerate source face record |
| `edges_two_faces` | Those edges incident to exactly two nondegenerate source face records |
| `edges_nonmanifold` | Those edges incident to more than two nondegenerate source face records |
| `bbox_min_mm`, `bbox_max_mm` | Componentwise bounds of all parsed vertices, including degenerate ones |
| `spans_mm` | Componentwise `bbox_max_mm - bbox_min_mm`; descriptive only, no dimension comparison |

Each nondegenerate triangle contributes exactly three edge incidences. An edge
count uses distinct **source facet records**, not unique face keys; duplicates
are counted and flagged rather than silently removed. Degenerate faces create
no self-edges and no edge incidences. They still affect vertex counts and bounds.
The three edge categories partition `edges_unique`. Internally preserve
0-based source facet indices so later diagnostics can identify offending source
records; this design does not promise full coordinate/face/edge dumps or SVGs.

An **edge-closed candidate** requires `faces_for_edges > 0`, zero degenerate
faces, zero duplicate extras, zero boundary edges and zero nonmanifold edges.
Other completed inputs have findings. An input consisting only of degenerate
faces completes with findings, rather than becoming a candidate because E = 0.
Malformed, nonfinite, out-of-profile or over-limit inputs are rejected, with a
reason and no partial numeric summary. These labels do not define public
statuses, exit codes, or aggregation with dimension results.

No report may call an edge-closed candidate simply "manifold", "watertight",
"printable", "safe", or a passed manufacturing check. In particular:

- Edge incidence does not prove complete **vertex-manifoldness**. Two closed
  tetrahedra touching at just one vertex have V = 7, F = 8, E = 12, every edge
  incident to two faces, and no duplicate/degenerate face; the shared vertex has
  two disconnected fans. The offline experiment constructs this counterexample.
- It does not check self-intersection, overlapping shells, nesting, volume,
  consistent winding, stored normals, outward normals, or orientability.
  Reversing every face gives the same counters. A duplicated triangle also has
  every edge twice; the separate duplicate counter prevents that false candidate.
- It cannot establish actual holes, hole centres/diameters, wall thickness,
  clearance, manufacturing suitability or the geometry of a physical part.
  Boundary edges are mesh seams, not evidence of a CAD bore: a closed bore can
  have zero boundary edges, while an export crack can have boundary edges.

## Checked-in sample expectations

All four original fixtures are tiny ASCII STL in millimetres. Normals are
intentionally zero placeholders: these samples demonstrate adjacency, not normal
validation. A = (0,0,0), B = (1,0,0), C = (0,1,0), D = (0,0,1).

| File | Construction | F total / degenerate | V | E | Boundary / two-face / >2-face | Bounds min to max (mm) |
| --- | --- | --- | --- | --- | --- | --- |
| `closed-tetra.stl` | ACB, ABD, ADC, BCD | 4 / 0 | 4 | 6 | 0 / 6 / 0 | (0,0,0) to (1,1,1) |
| `open-tetra.stl` | Same tetrahedron without BCD | 3 / 0 | 4 | 6 | 3 / 3 / 0 | (0,0,0) to (1,1,1) |
| `nonmanifold-edge.stl` | ABC, BA(0,-1,0), ABD; AB has three incident faces | 3 / 0 | 5 | 7 | 6 / 0 / 1 | (0,-1,0) to (1,1,1) |
| `degenerate-faces.stl` | AB(2,0,0) and AAC | 2 / 2 | 4 | 0 | 0 / 0 / 0 | (0,0,0) to (2,1,0) |

Every fixture has zero duplicate extras. Full summaries, including spans and
`faces_for_edges`, live in [expected.json](../../fixtures/topology-design/expected.json).
The open and closed tetrahedra have identical outer spans, demonstrating why
topology findings cannot be inferred from the dimension check.

### Reproduce fixture counts offline

Save the following as a temporary Python file **outside** the checkout, then run
it with Python 3.11+ from the repository root. It only reads the four trusted
fixtures and their expected summaries. It is not a general STL parser and does
not validate malformed input or the proposed limits.

```python
from collections import Counter
import json
from pathlib import Path

root = Path("fixtures/topology-design")
for filename, expected in json.loads((root / "expected.json").read_text()).items():
    lines = (root / filename).read_text(encoding="ascii").splitlines()
    points = [tuple(map(float, line.split()[1:])) for line in lines
              if line.strip().startswith("vertex ")]
    assert len(points) % 3 == 0
    assert sum(line.strip().startswith("facet normal ") for line in lines) == len(points) // 3
    edges, faces = Counter(), Counter()
    degenerate = 0
    for i in range(0, len(points), 3):
        a, b, c = points[i:i + 3]
        u, v = [b[j] - a[j] for j in range(3)], [c[j] - a[j] for j in range(3)]
        cross = (u[1]*v[2] - u[2]*v[1], u[2]*v[0] - u[0]*v[2], u[0]*v[1] - u[1]*v[0])
        if cross == (0, 0, 0):
            degenerate += 1
            continue
        faces[tuple(sorted((a, b, c)))] += 1
        edges.update(tuple(sorted(pair)) for pair in ((a, b), (b, c), (c, a)))
    low = [min(p[j] for p in points) for j in range(3)]
    high = [max(p[j] for p in points) for j in range(3)]
    actual = dict(
        faces_total=len(points) // 3, faces_degenerate=degenerate,
        faces_for_edges=len(points) // 3 - degenerate,
        faces_duplicate_extra=sum(n - 1 for n in faces.values()),
        vertices_unique=len(set(points)), edges_unique=len(edges),
        edges_boundary=sum(n == 1 for n in edges.values()),
        edges_two_faces=sum(n == 2 for n in edges.values()),
        edges_nonmanifold=sum(n > 2 for n in edges.values()),
        bbox_min_mm=low, bbox_max_mm=high,
        spans_mm=[hi - lo for lo, hi in zip(low, high)],
    )
    assert actual == expected, (filename, actual, expected)
    print("PASS", filename)
```

## Evidence from this design experiment

The separate standard-library prototype parsed all four ASCII files and
asserted every field in `expected.json`. In-memory binary encodings of the same
integer vertices, including headers beginning with `solid`, produced the same
summaries. ASCII metre/mm equivalents agreed. Signed zero merged; a `1e-12` mm
nearby vertex did not merge. Vertex-touching, duplicate-face, reversed-winding
and tiny-area counterexamples behaved as described above.

Ten negative controls were rejected: empty ASCII, truncated binary, binary
trailing bytes, NaN normal, infinite vertex, coordinate outside the profile,
missing `endfacet`, non-ASCII input, byte-cap excess, and face-cap excess. These
are finite experiments, not exhaustive parser coverage. The prototype measures
per-fixture time and records its Python/platform information in external
validation evidence; sub-millisecond/millisecond results on these tiny samples
are not a 0.5-second guarantee or a benchmark for large/customer meshes.
Hash counters have expected linear work and linear storage in the facet count;
Python object memory can substantially exceed the input byte size. Neither the
caps nor the tiny timing measurements establish a peak-memory budget.

The design handoff includes the prototype and machine-readable results in the
task's separate validation directory. The repository's reproduction snippet and
fixtures are sufficient to verify the committed expected counts independently
of that directory. No third-party checker was copied, refactored, or downloaded.

## Follow-up implementation steps and completion criteria

These are future work, not changes delivered here. Keep them isolated from the
existing dimension path until an explicit interface proposal is approved.

1. **Standalone bounded parser.** Specify/freeze the profile above; enforce a
   bounded file read, complete syntax, encoding selection, finite values and both
   caps. Done when tests cover ASCII/binary nominal inputs, `solid` binary
   headers, truncation/count mismatch/trailing bytes, empty/malformed/nonfinite
   inputs, unsupported units/dialects, exact limit boundaries and conversion
   bounds, with deterministic rejection and no partial reports.
2. **Standalone identity and counter module.** Implement the documented float
   identity, zero-area predicate, duplicate count and edge incidence. Done when
   all four committed summaries agree, +0/-0 and representably distinct nearby
   points behave as specified, duplicates/opposite winding are counted, source
   facet indices are retained, degenerate-only inputs have findings, and the
   vertex-touching counterexample remains a candidate with an explicit warning
   about the unperformed vertex test. Confirm invariance under facet ordering.
3. **Resource and precision evaluation.** Measure wall time and peak memory for
   representative ASCII/binary meshes approaching both caps, not just tiny
   fixtures. Add numeric cancellation/underflow cases and document binary/ASCII
   differences. Done when measurements justify retaining or tightening the
   limits and claims; no latency target is assumed. Do not advertise robust
   geometric degeneracy detection without stronger predicates and evidence.
4. **Separate interface review.** Propose any opt-in CLI/MCP/report integration
   in another change, including output size and rejected-input semantics. Done
   only after explicit interface review and regression evidence that the legacy
   dimension JSON bytes, argument schema and exits still match the baseline.
   Never repurpose dimension `tolerance_mm` or imply manufacture acceptance.

GLB topology parsing, vertex-link manifold checks, self-intersection, reliable
normal/orientation tests, proximity welding, three-view SVG highlights, MCP
extensions, automatic CAD repairs, and automatic PR comments are out of this
delivery. Full production performance and real manufacturing validation remain
unperformed.
