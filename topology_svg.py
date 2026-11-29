"""Static projections of the existing bounded topology report, never a full mesh."""

from html import escape
import textwrap


STYLES = (
    ("boundary_edges", "#b83226", ""),
    ("nonmanifold_edges", "#7653b6", "8 3"),
    ("duplicate_facets", "#007b83", "3 3"),
    ("degenerate_facets", "#9a6200", "9 3 2 3"),
)


def _xml(value):
    text = str(value)
    text = "".join(c if c in "\t\n\r" or 0x20 <= ord(c) <= 0xD7FF
                   or 0xE000 <= ord(c) <= 0xFFFD or 0x10000 <= ord(c) <= 0x10FFFF
                   else "\ufffd" for c in text)
    return escape(text, quote=True)


def render_svg(report):
    """Render a valid topology_report dict deterministically without reading files."""
    if report["status"] == "invalid":
        raise ValueError("invalid topology report has no SVG")
    summary, diagnostics = report["summary"], report["diagnostics"]
    low, high = summary["bbox_min_mm"], summary["bbox_max_mm"]
    lines = ['<svg xmlns="http://www.w3.org/2000/svg" width="1128" height="796" '
             'viewBox="0 0 1128 796" role="img" aria-labelledby="title description">',
             f'<title id="title">MeshAssert bounded topology diagnostics | Source: {_xml(report["file"])}</title>',
             '<desc id="description">Three CAD mm projections of capped source findings, '
             'not the full mesh. An edge-closed candidate is not a manifold or watertight '
             'certificate, or manufacturing acceptance.</desc>',
             '<rect width="1128" height="796" fill="#f3f5f7"/>',
             '<g font-family="sans-serif" fill="#202d3b">']

    def text(x, y, value, size=14, **attributes):
        attrs = " ".join(f'{key}="{_xml(value)}"' for key, value in attributes.items())
        lines.append(f'<text x="{x}" y="{y}" font-size="{size}" {attrs}>{_xml(value)}</text>')

    text(24, 35, "MeshAssert | bounded topology diagnostics", 24, **{"font-weight": "bold"})
    source_lines = textwrap.wrap("Source: " + report["file"], 72)
    if len(source_lines) > 3:
        source_lines = source_lines[:3]
        source_lines[-1] = source_lines[-1][:-1] + "…"
    for index, part in enumerate(source_lines):
        text(24, 61 + index * 18, part, 12, **{"data-source": "true"})
    text(24, 124, f'Status: {report["status"]} | source facets: {summary["faces_total"]}', 17)
    text(24, 150, "CAD mm | XY / XZ / YZ | projected findings only; not the full mesh", 14)
    text(24, 174, "Frame uses full input bounds. Coincident projections may overlap; hover/focus for source details.", 13)

    for panel, (name, u, v) in enumerate((("XY", 0, 1), ("XZ", 0, 2), ("YZ", 1, 2))):
        lines.append(f'<g data-projection="{name}" transform="translate({24 + panel * 360} 192)">')
        lines.append('<rect width="352" height="386" rx="8" fill="white" stroke="#ccd4dd"/>')
        text(18, 28, f"{name} | CAD mm", 17, **{"font-weight": "bold"})
        lines.append('<rect x="42" y="62" width="276" height="276" fill="#fafbfc" stroke="#d9dfe6"/>')
        du, dv = high[u] - low[u], high[v] - low[v]
        span = max(du, dv) or 1.0
        pad_u, pad_v = (1 - du / span) / 2, (1 - dv / span) / 2

        def project(point):
            # Divide first: reciprocal scaling would overflow for subnormal spans.
            return (42 + (pad_u + (point[u] - low[u]) / span) * 276,
                    62 + (1 - pad_v - (point[v] - low[v]) / span) * 276)

        text(42, 362, f'{"XYZ"[u]}: {low[u]:.6g} to {high[u]:.6g}', 12)
        text(42, 379, f'{"XYZ"[v]}: {low[v]:.6g} to {high[v]:.6g}', 12)
        for category, color, dash in STYLES:
            for item in diagnostics[category]["items"]:
                points = item["vertices_mm"]
                if "facet_index" in item:
                    source = f'facet_index={item["facet_index"]}'
                else:
                    source = (f'facet_indices={item["facet_indices"]}; '
                              f'shown={len(item["facet_indices"])} total={item["facet_indices_total"]} '
                              f'truncated={str(item["facet_indices_truncated"]).lower()}')
                detail = f'{category}; {source}; vertices_mm={points}'
                if len(points) == 3:
                    points = [*points, points[0]]
                pixels = " ".join(f"{x:.3f},{y:.3f}" for x, y in map(project, points))
                lines.append(f'<polyline data-category="{category}" points="{pixels}" fill="none" '
                             f'stroke="{color}" stroke-width="3" stroke-dasharray="{dash}" '
                             'stroke-linecap="round" stroke-linejoin="round" tabindex="0" '
                             f'role="img" aria-label="{_xml(detail)}"><title>{_xml(detail)}</title></polyline>')
        if not any(group["items"] for group in diagnostics.values()):
            text(88, 205, "No shown findings", 17)
        lines.append('</g>')

    for index, (category, color, dash) in enumerate(STYLES):
        group = diagnostics[category]
        y = 609 + index * 24
        lines.append(f'<line x1="24" y1="{y - 5}" x2="52" y2="{y - 5}" '
                     f'stroke="{color}" stroke-width="3" stroke-dasharray="{dash}"/>')
        text(64, y, f'{category}: shown={len(group["items"])} total={group["total"]} '
             f'truncated={str(group["truncated"]).lower()}', 14)
    text(24, 721, "At most 20 items/category and 20 source indices/item; facet indices are zero-based.", 13)
    text(24, 746, "An edge-closed candidate is not a manifold or watertight certificate, or manufacturing acceptance.", 13)
    text(24, 771, "No repair. Vertex links, intersections, orientation, overlap and volume are untested.", 13)
    lines.extend(('</g>', '</svg>'))
    return "\n".join(lines) + "\n"
