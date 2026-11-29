"""Reproduce illustrative broken/fixed SVGs from controlled tetrahedron fixtures."""

import argparse
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from topology_cli import topology_report
from topology_svg import render_svg


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New directory to create; existing paths are refused.")
    args = parser.parse_args()
    renders = []
    for label, fixture, expected in (("broken", "open-tetra.stl", (1, 3)),
                                     ("fixed", "closed-tetra.stl", (0, 0))):
        relative = f"fixtures/topology-design/{fixture}"
        code, report = topology_report(str(ROOT / relative), "mm")
        if (code, report.get("summary", {}).get("edges_boundary")) != expected:
            parser.error(f"unexpected {label} fixture result: {report}")
        report["file"] = relative
        renders.append((label, render_svg(report).encode("utf-8")))
    try:
        args.output.mkdir()
        for label, data in renders:
            with (args.output / f"{label}.svg").open("xb") as stream:
                stream.write(data)
    except OSError as error:
        parser.exit(2, f"Demo output error: {error}\n")
    print("Synthetic missing-face example: broken=1 (3 boundary edges), fixed=0 (candidate only).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
