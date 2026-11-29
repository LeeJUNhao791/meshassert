# Standalone topology interface

Date: 2026-11-29. Frozen scope for the approved local interface implementation.

Assumptions: inputs are local/static; explicit units are `mm` or `m`. Reuse the
existing bounded incidence core without changing its parsing, summary or numeric
policy. Keep the dimension CLI and `meshassert_verify` behavior unchanged.
Choose a separate `topology_cli.py` over extending the dimension command: it
needs no dimension contract, GLB, Node.js or MCP package. The MCP tool calls the
same Python report function directly, avoiding another process/protocol layer.

CLI: `python topology_cli.py --stl PATH --stl-unit mm|m`. JSON goes to stdout,
with deterministic formatting and no NaN. Exit/status: `0/edge_closed_candidate`,
`1/findings`, `2/invalid`. Invalid files, paths, units and command syntax produce
one invalid report with `error` and no partial summary/diagnostics. `--help`
prints normal help and exits zero. Use `--stl=--name.stl` for switch-like paths.

Valid reports contain `status`, `file`, `summary` (unchanged core summary), and
`diagnostics`. Categories are `boundary_edges`, `nonmanifold_edges`,
`duplicate_facets`, `degenerate_facets`. Each category has `total`, `items`,
`truncated`; first 20 items follow first source encounter order. Edge/duplicate
items include `vertices_mm`, `facet_indices` (zero-based, first 20),
`facet_indices_total` and `facet_indices_truncated`. Degenerate items include
`facet_index` and the three source `vertices_mm` in source order. Coordinates
remain in the original CAD XYZ frame, normalized to millimetres. Duplicate
category totals count groups; summary `faces_duplicate_extra` counts extra
source facets. The core retains vertex-ID triples only for degenerate facets
to provide those coordinates. All output lists have fixed bounds.

MCP: `meshassert_topology(stl_path, stl_unit)` returns `{exit_code, report}` with
`readOnlyHint=true`, `openWorldHint=false`. Both arguments are required and
`stl_unit` has the `mm`/`m` enum. File/path/parser errors return structured
`2/invalid`; missing arguments, nonstrings and unsupported units remain SDK
validation errors. Relative paths use server launch cwd.
No shell, network, input modification, geometry repair or global config edits.

The 16 MiB, 100000-facet and +/-1000000 mm limits stay unchanged. Candidate
means only nonempty edge incidence with two nondegenerate source facets per
edge and no duplicate/degenerate findings. Vertex-manifoldness, intersections,
orientation, shell overlap, volume and manufacturing suitability are untested.
No tolerance welding; binary64 zero-area may underflow or cancel.

Verification plan:

1. Add CLI/report tests and SDK tests; retain expected missing-interface RED.
2. Add the small report/CLI adapter, internal degenerate IDs and MCP function;
   verify statuses, diagnostics, malformed inputs, units, caps and read-only hashes.
3. Run the full SDK/core suite, legacy verifier, and byte comparisons for all
   nine legacy cases against the base commit; document usage/limits and commit
   locally. No server restart, push, PR or merge.
