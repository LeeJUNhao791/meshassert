# Standalone STL topology implementation plan

Date: 2026-11-29. Implements steps 1–3 of [the approved design](stl-edge-incidence.md).

Assumptions: files are local/static, units are explicit, Python binary64 identity
and numerical zero-area are the intended screen. No existing entry point changes.

Files: `stl_topology.py` owns parsing and counting; `tests/test_stl_topology.py`
owns independent fixtures and malformed-input/limit/precision tests. This document
also records internal usage. No dependencies or new public CLI.

ASCII parsing is line-oriented: `facet normal`, `outer loop`, each `vertex`,
`endloop` and `endfacet` require separate lines. Empty lines and horizontal
spaces/tabs are accepted; combined records and split fields are rejected.

API: `analyze_stl(path, *, unit) -> TopologyResult`. `unit` is `mm` or `m`.
Invalid input raises `STLTopologyError` (a `ValueError`) with a reason and no
result. File-system errors remain `OSError`. `result.summary` contains every
numeric design field plus encoding, units, CAD frame, policy names, an
`edge_closed_candidate` boolean and limitations. Diagnostic attributes preserve
vertex coordinates, edge-to-source-facet indices, duplicate source groups and
degenerate source indices; indices are zero-based. The separate
[interface addition](stl-topology-interface.md) also retains source-order
`degenerate_vertex_ids` triples aligned with `degenerate_facets` for diagnostics.
This is an internal Python
contract only, with no CLI/MCP schema or serialization promise.
Edge keys are sorted vertex-ID pairs; duplicate keys are sorted vertex-ID
triples. IDs index `vertices_mm`, assigned in first-occurrence order. Only
groups with more than one nondegenerate source facet appear in
`duplicate_facets`; all such source records remain in `edge_facets`.

- [x] Write tests for four complete summaries, strict parsing, exact identity,
  degenerate/duplicate incidence and limits; run and retain actual RED evidence.
- [x] Implement bounded `cap + 1` reading, exact binary selection, full ASCII
  grammar, finite/bounded normalization, then counting; run tests to GREEN.
- [x] Add meaningful precision and real byte/face boundary checks; measure
  representative large ASCII/binary files in fresh processes, recording wall
  time, Python/platform and peak memory outside the checkout.
- [x] Compare all nine legacy CLI cases byte-for-byte with the base commit;
  run `python verify.py` and the existing nine MCP tests. Retain logs externally.
- [x] Review diff against scope, document limits and measurements, commit locally.

Example (from the repository root):

```python
from stl_topology import analyze_stl

result = analyze_stl("fixtures/topology-design/closed-tetra.stl", unit="mm")
assert result.summary["edge_closed_candidate"]
assert result.summary["edges_two_faces"] == 6
```

An edge-closed candidate is only an incidence screen. Vertex links, intersections,
orientation, shell overlap, volume and manufacturing suitability are untested.
Tiny products may underflow and near-collinear products may cancel; no robust
geometric predicate or proximity welding is provided. Signed zero normalizes to
zero, but any representable difference remains distinct. Binary32 metre values
need not equal decimal ASCII millimetre values after normalization.

## Resource and precision observations

Fresh Python 3.11.4 (64-bit Anaconda) processes on Windows 10 build 26200
analyzed 100000 disjoint nondegenerate triangles with 300000 distinct vertices
and 300000 boundary edges. Time covers the analysis call including file reading;
memory is the Windows process peak working set, including the interpreter and
temporary parsing/counter allocations, not just retained result size.

| Input | Bytes | Wall seconds | Peak working set MiB |
| --- | ---: | ---: | ---: |
| Binary, 100000 facets | 5000084 | 1.712 | 179.9 |
| ASCII, 100000 facets | 9988930 | 4.412 | 206.3 |
| Same ASCII, padded with whitespace to byte cap | 16777216 | 4.605 | 251.7 |
| Binary near byte cap, 335542 facets: rejected by face cap | 16777184 | 0.017 | 35.8 |

The face cap limits accepted binary files to 5000084 bytes, so an accepted binary
cannot also approach 16 MiB. The near-byte-cap binary tests rejection, not large
mesh analysis. The byte-cap ASCII uses padding; it is not evidence for every
ASCII number/name distribution. These single-run observations support retaining
the bounded profile for this standalone offline implementation; they do not
establish a latency SLA, peak-memory ceiling, or production capacity. Python
object memory is much larger than the input, and tighter deployment budgets
would require separate evaluation.

Tests preserve both numerical failures: positive real area underflows for
`1e-200` mm sides, and a nonzero exact determinant cancels for vertices
`(0,0,0)`, `(x+u,x,0)`, `(x,x-u,0)` with `x=100000` and `u=ulp(x)`.
Binary32 `0.001 m` normalizes differently from ASCII `1 mm`; integer-coordinate
ASCII/binary agreement does not promise agreement for all exports. Test with
`python -m unittest discover -s tests -p test_stl_topology.py -v`.
