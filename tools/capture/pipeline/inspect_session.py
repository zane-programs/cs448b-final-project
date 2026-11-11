# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "opencv-python-headless", "plyfile"]
# ///
"""Stage 2b: fuse an ARKit session's LiDAR depth into one coloured point cloud, to check poses by eye.

    uv run tools/capture/pipeline/inspect_session.py raw/<session_id> [--work W]

Uses high-confidence depth (confidence = 2) only, every 4th depth pixel of every 5th frame, placed with the frame's
ARKit pose and intrinsics (poses.unproject_depth). Writes W/inspect/<session_id>_points.ply (or ./ without --work).

Worked if (§2.8 item 5): in any PLY viewer (or SuperSplat) the room is clean: walls flat, not doubled or smeared. That
proves the §1.4 pose and intrinsics conventions on real data. Depth is assumed to cover the same field of view as the
image (K scaled per axis); if the depth aspect differs from the image's and walls come out bent, that assumption is
what failed.
"""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from plyfile import PlyData, PlyElement

import poses
from common import die, read_json

EVERY_FRAME, EVERY_PIXEL = 5, 4


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("session", type=Path, help="raw/<session_id> (ARKit mode)")
    ap.add_argument("--work", type=Path, help="write into W/inspect/ instead of the current folder")
    args = ap.parse_args(argv)
    src = args.session.resolve()
    session = read_json(src / "session.json")
    if session["mode"] != "arkit":
        die("only ARKit sessions have depth")
    frames = [json.loads(ln) for ln in (src / "frames.jsonl").read_text().splitlines() if ln.strip()]
    print(f"read {src}: {len(frames)} frames, using every {EVERY_FRAME}th")
    frames = [f for f in frames if f.get("depth") and f.get("confidence")]  # null when the frame had no depth

    chunks, colours, aspect_warned = [], [], False
    for f in frames[::EVERY_FRAME]:
        depth = cv2.imread(str(src / f["depth"]), cv2.IMREAD_UNCHANGED)  # uint16 millimetres, 0 = none
        conf = cv2.imread(str(src / f["confidence"]), cv2.IMREAD_UNCHANGED)
        image = cv2.imread(str(src / f["image"]), cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
        dh, dw = depth.shape
        if not aspect_warned and abs(dw / dh - f["w"] / f["h"]) > 0.01:
            print(f"  note: depth {dw}x{dh} and image {f['w']}x{f['h']} differ in aspect; assuming the same field of view")
            aspect_warned = True
        K_depth = poses.scale_intrinsics(f["K"], dw / f["w"], dh / f["h"])
        v, u = np.mgrid[0:dh:EVERY_PIXEL, 0:dw:EVERY_PIXEL]
        ok = (conf[v, u] == 2) & (depth[v, u] > 0)
        u, v = u[ok] + 0.5, v[ok] + 0.5  # pixel centres; K is measured from the image corner
        d = depth[v.astype(int), u.astype(int)] / 1000.0
        chunks.append(poses.unproject_depth(K_depth, poses.matrix_from_row_major(f["T_world_cam"]), u, v, d))
        iu = np.clip((u * f["w"] / dw).astype(int), 0, image.shape[1] - 1)
        iv = np.clip((v * f["h"] / dh).astype(int), 0, image.shape[0] - 1)
        colours.append(image[iv, iu][:, ::-1])  # BGR -> RGB

    xyz = np.concatenate(chunks) if chunks else np.zeros((0, 3))
    rgb = np.concatenate(colours) if colours else np.zeros((0, 3), np.uint8)
    if not len(xyz):
        die("no high-confidence depth pixels")
    vertex = np.empty(len(xyz), dtype=[("x", "f4"), ("y", "f4"), ("z", "f4"),
                                       ("red", "u1"), ("green", "u1"), ("blue", "u1")])
    for i, k in enumerate("xyz"):
        vertex[k] = xyz[:, i]
    for i, k in enumerate(("red", "green", "blue")):
        vertex[k] = rgb[:, i]
    out_dir = args.work.resolve() / "inspect" if args.work else Path.cwd()
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{session['session_id']}_points.ply"
    PlyData([PlyElement.describe(vertex, "vertex")]).write(out)
    lo, hi = xyz.min(axis=0), xyz.max(axis=0)
    print(f"wrote {out}: {len(xyz):,} points, ARKit world bounds x {lo[0]:.2f}..{hi[0]:.2f}, "
          f"y {lo[1]:.2f}..{hi[1]:.2f}, z {lo[2]:.2f}..{hi[2]:.2f} m")
    print("Worked if: open it in a PLY viewer: walls are flat and single, the floor is level (constant y).")


if __name__ == "__main__":
    main()
