# Changelog

Dates are GitHub Release publication dates in UTC.

## Unreleased

## [v0.3.0](https://github.com/LeeJUNhao791/meshassert/releases/tag/v0.3.0) - 2026-12-01

Promotes [v0.3.0-preview.1](https://github.com/LeeJUNhao791/meshassert/releases/tag/v0.3.0-preview.1) to the stable `v0.3.0` release:

- Add bounded STL edge-incidence analysis (`topology_cli.py` and optional read-only `meshassert_topology` MCP tool) for binary and strict ASCII STL inputs, with explicit `mm`/`m` units and source-facet diagnostics capped at 20 items per category. An `edge_closed_candidate` status does not establish manifoldness, watertightness, printability, or manufacturing suitability; the existing dimension workflow and `meshassert_verify` remain unchanged. [#11](https://github.com/LeeJUNhao791/meshassert/pull/11) [#12](https://github.com/LeeJUNhao791/meshassert/pull/12)
- Add opt-in offline XY/XZ/YZ SVG projections (`--svg`) and controlled missing-face/complete tetrahedron examples (`docs/assets/topology/broken.svg`, `docs/assets/topology/fixed.svg`), and embed their previews in both READMEs. [#13](https://github.com/LeeJUNhao791/meshassert/pull/13)

## [v0.3.0-preview.1](https://github.com/LeeJUNhao791/meshassert/releases/tag/v0.3.0-preview.1) - 2026-11-29

- Add bounded STL edge-incidence analysis for binary and strict ASCII inputs, with explicit units, source-facet diagnostics and documented numerical/input limits. An `edge_closed_candidate` does not establish manifoldness, watertightness, printability or manufacturing suitability. [#11](https://github.com/LeeJUNhao791/meshassert/pull/11)
- Expose the separate analysis through the standard-library-only `topology_cli.py` and optional read-only `meshassert_topology` MCP tool. Reports cap finding categories and incident source-facet lists at 20, with totals and truncation flags. The existing dimension CLI and `meshassert_verify` behavior are unchanged. [#12](https://github.com/LeeJUNhao791/meshassert/pull/12)
- Add opt-in offline XY/XZ/YZ SVG projections of capped findings and reproducible controlled missing-face/complete tetrahedron examples. These illustrate an explicit source change, not automatic/AI repair, a full mesh rendering or new desktop/device acceptance. [#13](https://github.com/LeeJUNhao791/meshassert/pull/13)
- Document the prerelease source archive, dependencies and companion manifest, checksums and controlled-fixture GIF. Keep v0.2.0 as the stable release.

## [v0.2.0](https://github.com/LeeJUNhao791/meshassert/releases/tag/v0.2.0) - 2026-11-28

- Document persistent Codex launch settings, including an explicit working directory, and record five direct desktop MCP checks on a sourced Hammond 1590B product model with input hashes.
- Add an optional local, read-only MCP stdio tool that returns the existing CLI's complete JSON report and exit code, with official-client tests and bilingual setup guidance.
- Make the release badges track the latest published GitHub Release.
- Add a guide for checking STL and GLB exports from one CAD revision, using drawing dimensions, CAD axes, explicit STL units, and per-file JSON results. Include Hammond 1590B and failing ribbed-bracket examples. [#4](https://github.com/LeeJUNhao791/meshassert/pull/4)
- Add a Chinese quickstart, clearer result interpretation, contribution guidance, and issue/pull request templates. The documented scope remains overall digital X/Y/Z spans, not manufactured-part certification. [#5](https://github.com/LeeJUNhao791/meshassert/pull/5)

## [v0.1.1](https://github.com/LeeJUNhao791/meshassert/releases/tag/v0.1.1) - 2026-11-25

- Add GitHub Actions guidance for a required dimension check and JSON report uploads on either outcome.
- Show the downstream pull request gate: the 35 mm GLB passes, the 37 mm GLB fails on CAD Z, and the failed required check blocks merging.
- Include the original passing and failing CI JSON reports in the repository and source archive.

## Earlier releases

- [v0.1.0](https://github.com/LeeJUNhao791/meshassert/releases/tag/v0.1.0)
