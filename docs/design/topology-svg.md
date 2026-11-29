# Bounded topology SVG

Date: 2026-11-29. Approved local implementation scope.

Assumptions: local static STL, original CAD axes, explicit mm/m units. Add only
`--svg PATH` to `topology_cli.py`; a separate standard-library renderer consumes
the same bounded report, with no mesh parser, geometry repair or MCP parameter.
Default JSON bytes, exits and both MCP schemas/payloads stay unchanged.

Valid inputs optionally create a deterministic UTF-8 SVG exclusively (`xb`),
after analysis/rendering succeeds. Existing files, aliases to the input,
directories and missing output parents fail without overwrite. Stdout remains
the original topology JSON. Output errors produce stderr and exit 2 with empty
stdout. Invalid input/syntax
retains the existing invalid report/exit 2 and creates no SVG. No directory
creation or automatic output naming is added.

Three fixed XY/XZ/YZ panels map all summary bounds with equal scale per panel,
preserving aspect ratio, centering zero extents and normalizing before pixel
multiplication to handle tiny coordinates. Only capped findings are drawn,
never an inferred full mesh. Categories use distinct colors and line styles;
coincident projections can overlap. Each shape has accessible source coordinates
and zero-based facet indices, including shown/total/truncated source-index
counts. The visible legend states shown/total/truncated category counts. Full
bounds and CAD mm axes are labelled. SVG includes no scripts, external resources,
links or doctype; all source text is XML-escaped and invalid XML characters are
replaced. Source names wrap at 72 characters for at most three lines, with an
explicit ellipsis when elided and the full name in the accessible root title.
Candidate wording retains the non-manifold/non-watertight limitation. Committed
example SVG bytes are pinned against checkout newline conversion.

Verification:

1. RED: XML/projection/full-bounds/degenerate/extreme-coordinate/category and
   truncation tests, CLI create-only/invalid/unchanged JSON tests, demo assertions.
2. GREEN: minimal renderer, optional CLI write and reproducible synthetic demo
   using the existing missing-face and closed tetrahedron fixtures. Commit SVGs
   as illustrations, with no AI repair, CAD import, device or manufacturing claim.
3. Run dependency-free tests, full official SDK tests, legacy verifier and base
   byte comparisons. Root performs actual browser visual QA and independent
   specification/quality reviews before push/CI/merge.
