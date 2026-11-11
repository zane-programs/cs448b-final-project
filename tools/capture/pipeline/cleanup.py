# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "plyfile"]
# ///
"""Stage 9: automatic cleanup of the trained splat before the manual SuperSplat pass.

    uv run tools/capture/pipeline/cleanup.py --work W [--force]

Reads W/splat/master.ply (renderer frame, standard 3DGS PLY as Brush and gsplat write it) and W/frame.json, keeps
splats inside frame.json's crop_box with y >= -0.02 (nothing below the floor) and opacity >= 0.02, and writes
W/splat/clean.ply with every property unchanged (opacity stays a logit, as 3DGS PLYs store it).

Then open clean.ply in SuperSplat (https://superspl.at/editor), delete floaters and people, and export over clean.ply.
Because of that hand edit, this script refuses to overwrite a clean.ply newer than master.ply unless --force.

Writes W/reports/cleanup.json. Worked if: the removed counts are plausible and the crop matches the walkable floor.
"""
import argparse
from pathlib import Path

import numpy as np
from plyfile import PlyData, PlyElement

from common import die, read_json, write_report

MIN_Y = -0.02  # metres; the floor is at y = 0
MIN_OPACITY = 0.02


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--work", required=True, type=Path)
    ap.add_argument("--force", action="store_true", help="overwrite a clean.ply that may hold SuperSplat edits")
    args = ap.parse_args(argv)
    work = args.work.resolve()
    master, clean = work / "splat" / "master.ply", work / "splat" / "clean.ply"
    if not master.exists():
        die(f"{master} missing; train first")
    if clean.exists() and clean.stat().st_mtime > master.stat().st_mtime and not args.force:
        die(f"{clean} is newer than master.ply (SuperSplat edits?); pass --force to overwrite it")

    ply = PlyData.read(master)
    v = ply["vertex"].data
    print(f"read {master}: {len(v):,} splats")
    xyz = np.stack([v["x"], v["y"], v["z"]], axis=1)
    box = read_json(work / "frame.json")["crop_box"]
    in_box = np.all((xyz >= box["min"]) & (xyz <= box["max"]), axis=1)
    above_floor = xyz[:, 1] >= MIN_Y
    opaque = 1 / (1 + np.exp(-v["opacity"].astype(np.float64))) >= MIN_OPACITY  # stored as a logit
    keep = in_box & above_floor & opaque

    PlyData([PlyElement.describe(v[keep], "vertex")], text=False, byte_order="<",
            comments=ply.comments, obj_info=ply.obj_info).write(clean)
    report = {
        "input_splats": int(len(v)),
        "removed_outside_crop_box": int((~in_box).sum()),
        "removed_below_floor": int((in_box & ~above_floor).sum()),
        "removed_transparent": int((in_box & above_floor & ~opaque).sum()),
        "kept": int(keep.sum()),
        "crop_box": box,
    }
    print(f"wrote {clean}: {report['kept']:,} splats kept; removed {report['removed_outside_crop_box']:,} outside the "
          f"crop box, {report['removed_below_floor']:,} below y = {MIN_Y}, {report['removed_transparent']:,} with "
          f"opacity < {MIN_OPACITY}")
    write_report(work, "cleanup", report)
    print("Worked if: those counts look plausible. Next: open clean.ply in SuperSplat, remove floaters and people, "
          "export over clean.ply.")


if __name__ == "__main__":
    main()
