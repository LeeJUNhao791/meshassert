# Standalone STL edge-incidence screen

This separate command reads one local STL, using only Python 3.11+ standard
library modules. It does not need a dimension contract, GLB, Node.js or MCP.
The existing dimension command and `meshassert_verify` reports are unchanged.

```sh
python topology_cli.py --stl fixtures/topology-design/closed-tetra.stl --stl-unit mm
python topology_cli.py --stl fixtures/topology-design/open-tetra.stl --stl-unit mm
```

Both arguments are required. Units are exactly `mm` or `m`; metres are converted
to millimetres. Coordinates remain in CAD XYZ with no rotation or recentering.
Relative paths use the process working directory. For paths starting with `--`,
use the equals form: `--stl=--part.stl`. Quote paths containing spaces.

| Exit | JSON `status` | Meaning |
| --- | --- | --- |
| 0 | `edge_closed_candidate` | Nonempty edge incidence; every edge has two nondegenerate source facets, with no duplicate or degenerate findings |
| 1 | `findings` | Boundary edges, edges with more than two facets, duplicate facets or numerically zero-area facets |
| 2 | `invalid` | Input/path/units/command syntax is outside the supported profile; no partial analysis |

Except for `--help`, stdout contains exactly one JSON report. Invalid reports
contain `error`; file-analysis reports also retain the supplied `file` path.
Valid reports contain the full `summary` and four `diagnostics` categories:
`boundary_edges`, `nonmanifold_edges`, `duplicate_facets`, `degenerate_facets`.

Each category includes `total`, at most 20 `items`, and `truncated`. Items follow
first source encounter order for that file. Edge/duplicate items include
`vertices_mm`, at most 20 zero-based `facet_indices`, `facet_indices_total`, and
`facet_indices_truncated`. Degenerate items include `facet_index` and the three
source `vertices_mm` in source order. The duplicate category's total counts
groups; `summary.faces_duplicate_extra` counts extra source records. This cap
also applies when one edge/duplicate group has 100000 incident source facets.

## Local MCP tool

The optional [MCP server](mcp.md) also exposes `meshassert_topology`:

```json
{"stl_path": "C:/cad/part.stl", "stl_unit": "mm"}
```

Both arguments are schema-required strings; `stl_unit` is the `mm`/`m` enum.
Normal results for all three statuses have structured `{exit_code, report}`
with `is_error=False`; `report` equals the parsed standalone CLI report for the
same path/unit/cwd. Missing arguments, nonstrings and unsupported enum values
are SDK tool errors without a structured report. File/path/parser failures
that reach the tool return structured `2/invalid`. The tool is annotated
read-only and closed-world, does not modify inputs, and makes no network calls.
Relative paths use the server's launch working directory. Its local-user file
permissions still apply; the annotation does not enforce path restrictions.

## Profile and limits

The whole analysis is rejected above 16 MiB (16777216 bytes), above 100000
source facets, for zero facets, or for nonfinite coordinates/normals. Every
coordinate component after normalization must be within +/-1000000 mm. Both
binary and a strict ASCII profile are supported; see the [parsing and counting
contract](design/stl-edge-incidence.md) for full grammar and precision details.

Vertices merge only on exact binary64 equality after conversion to millimetres;
signed zero normalizes to zero. There is no tolerance welding. Binary32 metre
exports may not exactly match decimal ASCII millimetre exports. Degenerate
facets use a binary64 cross-product zero test, which may underflow or cancel;
they remain in overall bounds but contribute no edges. Duplicate nondegenerate
facets remain in edge incidence. Stored normal direction is ignored.

**An edge-closed candidate does not establish a manifold or watertight solid,
printability, or manufacturing acceptance.** Vertex links, self-intersections,
orientation, disconnected components, shell overlap and volume are untested.
No geometry is repaired. The dimension workflow checks overall spans separately;
dimension `pass` implies no topology result.

Run the dependency-free CLI/core tests from the repository root:

```sh
python -B -m unittest discover -s tests -p "test_*topology*.py" -v
```

With the optional SDK installed, `python -B -m unittest discover -s tests -v`
also checks both MCP tools, CLI/report parity, schema errors and input hashes.
