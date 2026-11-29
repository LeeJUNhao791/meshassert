"""Internal bounded STL incidence screen, independent of the dimension workflow.

See docs/design/stl-edge-incidence.md for the input and counting contract.
Only analyze_stl reads a file; malformed inputs never return partial results.
"""

from dataclasses import dataclass
import io
import math
from pathlib import Path
import re
import struct


MAX_BYTES = 16 * 1024 * 1024
MAX_FACES = 100_000
MAX_COORDINATE_MM = 1_000_000
LIMITATIONS = (
    "Edge incidence does not establish vertex-manifoldness, self-intersection, "
    "orientation, shell overlap, volume or manufacturing suitability. "
    "Numerical zero-area uses binary64 cross products, which can underflow or "
    "cancel; this is not an exact geometric predicate. No proximity welding."
)
_NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?\Z")


class STLTopologyError(ValueError):
    """The entire input is outside the bounded STL profile."""


@dataclass
class TopologyResult:
    """Internal summary and source diagnostics (facet indices are zero-based)."""

    summary: dict
    vertices_mm: tuple
    edge_facets: dict
    duplicate_facets: dict
    degenerate_facets: tuple
    degenerate_vertex_ids: tuple


def _numbers(tokens):
    if not all(_NUMBER.fullmatch(token) for token in tokens):
        raise STLTopologyError("invalid ASCII number")
    values = tuple(map(float, tokens))
    if not all(math.isfinite(value) for value in values):
        raise STLTopologyError("nonfinite normal or vertex")
    return values


def _ascii_facets(data):
    try:
        text = data.decode("ascii")
    except UnicodeDecodeError as error:
        raise STLTopologyError("ASCII profile requires ASCII bytes without BOM") from error

    # Universal newlines accept LF, CRLF and CR; only spaces/tabs are horizontal whitespace.
    lines = (line.strip(" \t\r\n") for line in io.StringIO(text, newline=None))
    lines = (line for line in lines if line)

    def tokens():
        return re.split(r"[ \t]+", next(lines, ""))

    def expect(words, count):
        parts = tokens()
        if len(parts) != count or [p.lower() for p in parts[:len(words)]] != words:
            raise STLTopologyError("incomplete or malformed ASCII facet")
        return parts[len(words):]

    if tokens()[0].lower() != "solid":
        raise STLTopologyError("ASCII STL must start with a solid line")
    count = 0
    while True:
        parts = tokens()
        if parts[0].lower() == "endsolid":
            if count == 0:
                raise STLTopologyError("face count must be 1 through 100000")
            if next(lines, None) is not None:
                raise STLTopologyError("unconsumed ASCII content after endsolid")
            return
        if len(parts) != 5 or [p.lower() for p in parts[:2]] != ["facet", "normal"]:
            raise STLTopologyError("incomplete or malformed ASCII facet")
        count += 1
        if count > MAX_FACES:
            raise STLTopologyError("face count exceeds 100000")
        _numbers(parts[2:])
        expect(["outer", "loop"], 2)
        vertices = tuple(_numbers(expect(["vertex"], 4)) for _ in range(3))
        expect(["endloop"], 1)
        expect(["endfacet"], 1)
        yield vertices


def _binary_facets(data, count):
    if not 1 <= count <= MAX_FACES:
        raise STLTopologyError("face count must be 1 through 100000")
    for index in range(count):
        values = struct.unpack_from("<12f", data, 84 + 50 * index)
        if not all(math.isfinite(value) for value in values):
            raise STLTopologyError("nonfinite normal or vertex")
        yield (values[3:6], values[6:9], values[9:12])


def _point_mm(point, scale):
    point = tuple(value * scale for value in point)
    if not all(math.isfinite(value) and abs(value) <= MAX_COORDINATE_MM for value in point):
        raise STLTopologyError("coordinate outside finite +/-1000000 mm profile")
    return tuple(0.0 if value == 0 else value for value in point)


def _zero_area(a, b, c):
    u = tuple(b[i] - a[i] for i in range(3))
    v = tuple(c[i] - a[i] for i in range(3))
    # shortcut: binary64 products may underflow/cancel; robust predicates need separate design.
    return (u[1] * v[2] - u[2] * v[1] == 0 and
            u[2] * v[0] - u[0] * v[2] == 0 and
            u[0] * v[1] - u[1] * v[0] == 0)


def analyze_stl(path, *, unit):
    """Analyze one static STL file in explicit mm/m, or raise without a result.

    The fixed caps are 16 MiB and 100000 source facets. The result is an internal
    Python API, not a dimension check or a complete manifold/manufacturing check.
    File-system errors propagate as OSError; profile errors use STLTopologyError.
    """
    if unit not in ("mm", "m"):
        raise STLTopologyError("unit must be explicit mm or m")
    with Path(path).open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise STLTopologyError("byte count exceeds 16 MiB")
    count = struct.unpack_from("<I", data, 80)[0] if len(data) >= 84 else None
    if count is not None and len(data) == 84 + 50 * count:
        encoding, facets = "binary", _binary_facets(data, count)
    else:
        encoding, facets = "ascii", _ascii_facets(data)

    vertices, edges, faces, degenerate, degenerate_ids = {}, {}, {}, [], []
    low, high = [math.inf] * 3, [-math.inf] * 3
    total = 0
    scale = 1000 if unit == "m" else 1
    for index, facet in enumerate(facets):
        total += 1
        points = tuple(_point_mm(point, scale) for point in facet)
        ids = []
        for point in points:
            if point not in vertices:
                vertices[point] = len(vertices)
            ids.append(vertices[point])
            for axis in range(3):
                low[axis] = min(low[axis], point[axis])
                high[axis] = max(high[axis], point[axis])
        if _zero_area(*points):
            degenerate.append(index)
            degenerate_ids.append(tuple(ids))
            continue
        faces.setdefault(tuple(sorted(ids)), []).append(index)
        a, b, c = ids
        for pair in ((a, b), (b, c), (c, a)):
            edges.setdefault(tuple(sorted(pair)), []).append(index)

    duplicates = {key: tuple(indices) for key, indices in faces.items() if len(indices) > 1}
    duplicate_count = sum(len(indices) - 1 for indices in duplicates.values())
    boundary = sum(len(indices) == 1 for indices in edges.values())
    nonmanifold = sum(len(indices) > 2 for indices in edges.values())
    for_edges = total - len(degenerate)
    summary = dict(
        encoding=encoding, source_unit=unit, coordinate_unit="mm", axis_frame="cad",
        identity_policy="exact_binary64_mm", degeneracy_policy="binary64_cross_zero",
        faces_total=total, faces_degenerate=len(degenerate), faces_for_edges=for_edges,
        faces_duplicate_extra=duplicate_count, vertices_unique=len(vertices),
        edges_unique=len(edges), edges_boundary=boundary,
        edges_two_faces=sum(len(indices) == 2 for indices in edges.values()),
        edges_nonmanifold=nonmanifold, bbox_min_mm=low, bbox_max_mm=high,
        spans_mm=[high[i] - low[i] for i in range(3)],
        edge_closed_candidate=(for_edges > 0 and not (degenerate or duplicate_count or boundary or nonmanifold)),
        limitations=LIMITATIONS,
    )
    return TopologyResult(summary, tuple(vertices),
                          {key: tuple(indices) for key, indices in edges.items()},
                          duplicates, tuple(degenerate), tuple(degenerate_ids))
