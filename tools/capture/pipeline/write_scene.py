# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "pycolmap==4.2.1"]
# ///
"""Stage 11: write a starter scene.json (architecture.md §13.1, SceneManifest) next to a copy of the .rad.

    uv run tools/capture/pipeline/write_scene.py --work W --id room-test --out public/scenes/room-test/

Reads W/splat/hall.rad, W/reports/{build_rad,train,align}.json, the aligned cameras in W/sparse/0, W/arkit/*.json and
W/clips.json. Writes <out>/scene.json and <out>/splats/hall.rad.
- views[0] "start" (also nav.spawn): the first ARKit camera of the reference world, level (pitch 0).
- nav.walkable: the convex hull of all camera positions on the floor, shrunk by 0.5 m. A starter only; for the hall
  the owner draws the polygons (02-3d-capture.md §5.4). The spawn is moved inside it if it falls outside.
- anchors, cutouts, models, obstacles: empty; authored later with the renderer's ?debug pick tool.

- The .rad's size and splat count go under `capture.splat_files` (the manifest itself has no fields for them).

Worked if: `pnpm validate-scene <out>/scene.json` passes.
"""
import argparse
import shutil
from pathlib import Path

import numpy as np
import pycolmap

import poses
from common import die, read_json, write_json

WALKABLE_INSET_M = 0.5
NAV_RADIUS_M = 0.3  # nav.radius: the player is a 0.3 m disc
SPAWN_CLEARANCE_M = NAV_RADIUS_M + 0.1  # a margin over the radius, so rounding cannot put the spawn too close
PLACEHOLDER_HALF_SIZE_M = 1.0


def manifest(scene_id: str, max_sh: int, start: dict, walkable: list, capture: dict) -> dict:
    """The scene.json shape, in one place: edit here if architecture.md §13.1 (SceneManifest) changes."""
    return {
        "version": 1,
        "id": scene_id,
        # No `transform`: the renderer frame is baked into the file.
        "splats": [{"id": "hall", "url": "splats/hall.rad", "paged": True}],
        "splatRender": {"antialiased": True, "maxSh": {"desktop": max_sh, "phone": 0}},
        "cutouts": [],
        "models": [],
        "anchors": [],
        "views": [{"id": "start", "pose": start}],
        "nav": {"eyeHeight": 1.6, "radius": NAV_RADIUS_M, "walkable": [walkable], "obstacles": [], "spawn": start},
        "capture": capture,
    }


def cross(a, b) -> float:
    """z of the 2D cross product: > 0 when b is counter-clockwise from a."""
    return float(a[0] * b[1] - a[1] * b[0])


def convex_hull(points: np.ndarray) -> np.ndarray:
    """Counter-clockwise hull of 2D points (Andrew's monotone chain)."""
    pts = sorted(set(map(tuple, np.round(points, 6))))
    if len(pts) < 3:
        return np.array(pts)

    def half(seq):
        out = []
        for p in seq:
            while len(out) >= 2 and cross(np.subtract(out[-1], out[-2]), np.subtract(p, out[-2])) <= 0:
                out.pop()
            out.append(p)
        return out[:-1]

    return np.array(half(pts) + half(pts[::-1]))


def inset(polygon: np.ndarray, d: float) -> np.ndarray:
    """A counter-clockwise convex polygon shrunk by d: clip it by each edge's half-plane moved d inwards."""
    out = polygon
    for i in range(len(polygon)):
        a, b = polygon[i], polygon[(i + 1) % len(polygon)]
        edge = (b - a) / np.linalg.norm(b - a)
        normal = np.array([-edge[1], edge[0]])  # points inside for a counter-clockwise polygon
        offset = normal @ a + d
        clipped = []
        for j in range(len(out)):
            p, q = out[j], out[(j + 1) % len(out)]
            fp, fq = normal @ p - offset, normal @ q - offset
            if fp >= 0:
                clipped.append(p)
            if fp * fq < 0:
                clipped.append(p + (q - p) * fp / (fp - fq))
        out = np.array(clipped)
        if len(out) < 3:
            return out
    return out


def inside(polygon: np.ndarray, p) -> bool:
    return all(cross(polygon[(i + 1) % len(polygon)] - polygon[i], np.asarray(p) - polygon[i]) > 0
               for i in range(len(polygon)))


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--work", required=True, type=Path)
    ap.add_argument("--id", required=True, help="scene id, e.g. room-test")
    ap.add_argument("--out", required=True, type=Path, help="scene folder, e.g. public/scenes/room-test/")
    args = ap.parse_args(argv)
    work = args.work.resolve()

    rad = work / "splat" / "hall.rad"
    if not rad.exists():
        die(f"{rad} missing; run build_rad.sh first")
    built = read_json(work / "reports" / "build_rad.json")
    align = read_json(work / "reports" / "align.json")
    train = read_json(work / "reports" / "train.json") if (work / "reports" / "train.json").exists() else {}
    clips = read_json(work / "clips.json")["clips"]

    # Aligned cameras: renderer frame.
    rec = pycolmap.Reconstruction(work / "sparse" / "0")
    cameras = {}
    for i in rec.reg_image_ids():
        pose = rec.image(i).cam_from_world()
        cameras[rec.image(i).name] = poses.camera_centre_and_forward(pose.rotation.matrix(), np.asarray(pose.translation))
    print(f"read {rad} ({rad.stat().st_size:,} bytes) and {len(cameras)} aligned cameras from {work / 'sparse' / '0'}")

    # Start view: the reference world's first ARKit frame that SfM registered; else the first registered image.
    ref_frames = []
    for path in sorted((work / "arkit").glob("*.json")):
        ref_frames += [f for f in read_json(path)["frames"] if f["world_id"] == align["reference_world"]]
    ref_frames.sort(key=lambda f: (f["t"] is None, f["t"], f["name"]))
    start_name = next((f["name"] for f in ref_frames if f["name"] in cameras), min(cameras))
    centre, forward = cameras[start_name]
    start = poses.walk_pose(centre, forward)
    start["pitch"] = 0.0

    xz = np.array([c[[0, 2]] for c, _ in cameras.values()])
    hull = convex_hull(xz)
    walkable = inset(hull, WALKABLE_INSET_M) if len(hull) >= 3 else hull
    # The player is a disc of nav.radius: the spawn must sit at least that far from every edge (the renderer's
    # validator checks this), so look for room a little further in.
    roomy = inset(walkable, SPAWN_CLEARANCE_M) if len(walkable) >= 3 else walkable
    if len(roomy) < 3:
        # Cameras too close together for a shrunk hull with room to stand (a test clip): a square placeholder.
        c, half = xz.mean(axis=0), PLACEHOLDER_HALF_SIZE_M
        walkable = np.array([c + [-half, -half], c + [half, -half], c + [half, half], c + [-half, half]])
        roomy = inset(walkable, SPAWN_CLEARANCE_M)
        print(f"  warning: the cameras span too little floor for a walkable polygon; using a "
              f"{2 * half:.0f} m square around them as a placeholder")
    if not inside(roomy, (start["x"], start["z"])):
        # Perimeter loops start on the hull's edge: walk the spawn towards the middle until it has room.
        middle = roomy.mean(axis=0)
        for t in np.linspace(0, 1, 101):
            p = (1 - t) * np.array([start["x"], start["z"]]) + t * middle
            if inside(roomy, p):
                start["x"], start["z"] = float(p[0]), float(p[1])
                break
        print(f"  start camera {start_name} was at the edge of the walkable area; spawn moved to "
              f"({start['x']:.2f}, {start['z']:.2f})")

    capture = {
        "transform_chain": align["transform_chain"],
        "sessions": sorted({c["session_id"] for c in clips}),
        "trainer": train.get("trainer", "unknown"),
        "build_lod": built["build_lod"],
        "splat_files": {"hall": {"bytes": rad.stat().st_size, "splats": int(built["splats"]),
                                 "mb_per_million": built["mb_per_million"]}},
        "frame": align["frame"],
        "start_camera": start_name,
    }
    scene = manifest(args.id, int(built["max_sh"]), start,
                     [[round(float(x), 3), round(float(z), 3)] for x, z in walkable], capture)

    out = args.out.resolve()
    (out / "splats").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(rad, out / "splats" / "hall.rad")
    write_json(out / "scene.json", scene)
    print(f"wrote {out / 'scene.json'} and {out / 'splats' / 'hall.rad'}")
    print(f"  start view at ({start['x']:.2f}, {start['z']:.2f}), yaw {np.degrees(start['yaw']):.0f} deg; "
          f"walkable polygon with {len(walkable)} corners")
    print(f"Worked if: pnpm validate-scene {out / 'scene.json'} passes.")


if __name__ == "__main__":
    main()
