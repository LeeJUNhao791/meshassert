"""Read-only bounded STL edge-incidence screen; separate from dimension checks."""

import argparse
import json
import sys

from stl_topology import analyze_stl


DIAGNOSTIC_LIMIT = 20


def _bounded(items, total):
    return {"total": total, "items": items, "truncated": total > len(items)}


def topology_report(stl_path, stl_unit):
    """Return (exit code, report); invalid input has no partial measurements."""
    try:
        result = analyze_stl(stl_path, unit=stl_unit)
    except (OSError, ValueError) as error:
        return 2, {"status": "invalid", "file": stl_path, "error": str(error)}

    def incidence_items(groups):
        items = []
        total = 0
        for vertex_ids, indices in groups:
            total += 1
            if len(items) < DIAGNOSTIC_LIMIT:
                items.append({
                    "vertices_mm": [list(result.vertices_mm[i]) for i in vertex_ids],
                    "facet_indices": list(indices[:DIAGNOSTIC_LIMIT]),
                    "facet_indices_total": len(indices),
                    "facet_indices_truncated": len(indices) > DIAGNOSTIC_LIMIT,
                })
        return _bounded(items, total)

    diagnostics = {
        "boundary_edges": incidence_items((edge, indices) for edge, indices in result.edge_facets.items()
                                          if len(indices) == 1),
        "nonmanifold_edges": incidence_items((edge, indices) for edge, indices in result.edge_facets.items()
                                             if len(indices) > 2),
        "duplicate_facets": incidence_items(result.duplicate_facets.items()),
        "degenerate_facets": _bounded([
            {"facet_index": index, "vertices_mm": [list(result.vertices_mm[i]) for i in ids]}
            for index, ids in zip(result.degenerate_facets[:DIAGNOSTIC_LIMIT],
                                  result.degenerate_vertex_ids[:DIAGNOSTIC_LIMIT])
        ], len(result.degenerate_facets)),
    }
    code = 0 if result.summary["edge_closed_candidate"] else 1
    return code, {"status": ("edge_closed_candidate", "findings")[code],
                  "file": stl_path, "summary": result.summary, "diagnostics": diagnostics}


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError(message)


def main():
    parser = _Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--stl", required=True, help="Local STL in CAD XYZ axes.")
    parser.add_argument("--stl-unit", required=True, choices=("mm", "m"), help="Explicit STL unit.")
    parser.add_argument("--svg", help="Create a bounded diagnostic SVG; refuse existing output paths.")
    try:
        args = parser.parse_args()
    except ValueError as error:
        code, report = 2, {"status": "invalid", "error": str(error)}
    else:
        code, report = topology_report(args.stl, args.stl_unit)
        if args.svg is not None and code != 2:
            from topology_svg import render_svg
            try:
                data = render_svg(report).encode("utf-8")
                with open(args.svg, "xb") as stream:
                    stream.write(data)
            except (OSError, ValueError) as error:
                print(f"SVG output error: {error}", file=sys.stderr)
                return 2
    print(json.dumps(report, indent=2, allow_nan=False))
    return code


if __name__ == "__main__":
    sys.exit(main())
