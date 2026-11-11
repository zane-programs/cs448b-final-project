# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "pycolmap==4.2.1"]
# ///
"""Stage 7: put the SfM model into the renderer frame (+Y up, metres, floor at y = 0, +X along the serving line).

    uv run tools/capture/pipeline/align.py --work W --init-frame     # first run: also writes a starter W/frame.json
    uv run tools/capture/pipeline/align.py --work W                  # after editing frame.json
    uv run tools/capture/pipeline/align.py --work W --arkit-only CLIP  # fallback when SfM failed for a clip

Steps (agents/capture-tooling.md §3.3, "align.py in detail"):
1. Pair SfM camera centres with ARKit camera centres by image name, per ARKit world (world_id).
2. Per world, a robust Sim(3) SfM -> ARKit world (pycolmap.estimate_sim3d_robust, 0.10 m inlier threshold).
3. Reference world = most inliers. Report each world's scale relative to it (metric consistency) and the angle
   between its +Y and the reference +Y (gravity agreement).
4. Transform the model by the reference Sim(3): it is now in metres with +Y up.
5. Floor: RANSAC plane with normal within 5 deg of +Y through sparse points more than 1.0 m below the median camera
   height.
6. Renderer frame from frame.json: shift (origin_x, floor_y, origin_z) to 0, then turn by yaw_deg about +Y.
7. Write W/sparse/0 and W/reports/align.json (every 4x4, for scene.json's capture.transform_chain).

--arkit-only CLIP skips SfM's poses: it builds the model from that clip's ARKit poses (§1.4 conversion), triangulates
points from the features already in W/colmap/database.db, and treats the result as already in its ARKit world.

Worked if: inlier ratio >= 80% per world, scale spread across worlds < 2%, floor RMS < 2 cm, and every tape check in
frame.json within 2%.
"""
import argparse
import shutil
from pathlib import Path

import numpy as np
import pycolmap

import poses
from common import check, die, read_json, write_json, write_report

INLIER_M = 0.10
FLOOR_BELOW_CAMERAS_M = 1.0
FLOOR_MAX_TILT_DEG = 5.0
FLOOR_TOLERANCE_M = 0.02
FLOOR_LEVEL_DEG = 2.0
CROP_MARGIN_M = 3.0
UP = np.array([0.0, 1.0, 0.0])


def as4x4(m34) -> np.ndarray:
    M = np.eye(4)
    M[:3, :] = m34
    return M


def angle_deg(a, b) -> float:
    a, b = np.asarray(a, float), np.asarray(b, float)
    return float(np.degrees(np.arccos(np.clip(a @ b / np.linalg.norm(a) / np.linalg.norm(b), -1.0, 1.0))))


def camera_centres(rec: pycolmap.Reconstruction) -> dict[str, np.ndarray]:
    return {rec.image(i).name: np.asarray(rec.image(i).projection_center()) for i in rec.reg_image_ids()}


def posed_frames(work: Path) -> dict[str, dict]:
    """Image name -> {world_id, T_world_cam (4x4)}, from every W/arkit/<clip>.json."""
    frames = {}
    for path in sorted((work / "arkit").glob("*.json")):
        for f in read_json(path)["frames"]:
            frames[f["name"]] = {"world_id": f["world_id"], "T": poses.matrix_from_row_major(f["T_world_cam"])}
    return frames


def fit_world(sfm: np.ndarray, arkit: np.ndarray) -> dict | None:
    """Robust Sim(3) mapping SfM centres onto ARKit centres; None if degenerate (e.g. all cameras on one line)."""
    ransac = pycolmap.RANSACOptions()
    ransac.max_error = INLIER_M  # metres: the error is measured on the ARKit (target) side
    ransac.random_seed = 0  # reproducible reports
    # pycolmap 4.2.1's docstring says this returns Sim3d | None; it actually returns
    # {"tgt_from_src": Sim3d, "num_inliers": int, "inlier_mask": array} or None.
    result = pycolmap.estimate_sim3d_robust(sfm, arkit, ransac)
    if result is None:
        return None
    sim = result["tgt_from_src"]
    M = as4x4(sim.matrix())
    inliers = np.asarray(result["inlier_mask"], dtype=bool)
    residual = np.linalg.norm(poses.apply(M, sfm) - arkit, axis=1)
    return {"M": M, "scale": float(sim.scale), "R": M[:3, :3] / sim.scale, "pairs": len(sfm),
            "inliers": int(inliers.sum()), "inlier_ratio": float(inliers.mean()),
            "rms_inlier_m": float(np.sqrt(np.mean(residual[inliers] ** 2))) if inliers.any() else None}


def fit_floor(points: np.ndarray, seed: int = 0, iterations: int = 2000) -> dict | None:
    """RANSAC plane, normal within FLOOR_MAX_TILT_DEG of +Y, then a least-squares refit on its inliers."""
    if len(points) < 3:
        return None
    rng = np.random.default_rng(seed)
    best = None
    for _ in range(iterations):
        a, b, c = points[rng.choice(len(points), 3, replace=False)]
        n = np.cross(b - a, c - a)
        if np.linalg.norm(n) < 1e-9:
            continue
        if angle_deg(n, UP) > FLOOR_MAX_TILT_DEG and angle_deg(-n, UP) > FLOOR_MAX_TILT_DEG:
            continue
        inliers = np.abs((points - a) @ (n / np.linalg.norm(n))) < FLOOR_TOLERANCE_M
        if best is None or inliers.sum() > best.sum():
            best = inliers
    if best is None or best.sum() < 10:
        return None
    q = points[best]
    centre = q.mean(axis=0)
    n = np.linalg.svd(q - centre)[2][2]
    n = n if n[1] > 0 else -n
    return {"floor_y": float(centre[1]), "rms_m": float(np.sqrt(np.mean(((q - centre) @ n) ** 2))),
            "tilt_deg": angle_deg(n, UP), "inliers": int(best.sum()), "candidates": len(points)}


def arkit_only_model(work: Path, clip: str) -> pycolmap.Reconstruction:
    """A model posed by ARKit alone, with points triangulated from the features and matches sfm.py stored."""
    database = work / "colmap" / "database.db"
    if not database.exists():
        die(f"{database} missing: run sfm.py first (its features and matches are reused)")
    frames = read_json(work / "arkit" / f"{clip}.json")["frames"]
    db = pycolmap.Database.open(database)
    db_images = {im.name: im for im in db.read_all_images()}
    rec = pycolmap.Reconstruction()
    for f in frames:
        im = db_images.get(f["name"])
        if im is None:
            continue
        if not rec.exists_camera(im.camera_id):
            camera = db.read_camera(im.camera_id)
            # ARKit intrinsics; it reports no lens distortion, so the OPENCV distortion terms are zero.
            camera.params = [*f["K"], 0.0, 0.0, 0.0, 0.0] if camera.model_name == "OPENCV" else camera.params
            rec.add_camera_with_trivial_rig(camera)
        R_cw, t_cw = poses.colmap_from_arkit(poses.matrix_from_row_major(f["T_world_cam"]))
        image = pycolmap.Image(name=f["name"], camera_id=im.camera_id, image_id=im.image_id)
        rec.add_image_with_trivial_frame(image, pycolmap.Rigid3d(np.hstack([R_cw, t_cw[:, None]])))
    db.close()
    if rec.num_images() < 2:
        die(f"--arkit-only {clip}: fewer than 2 of its frames are in {database}")
    out = work / "colmap" / f"arkit_only_{clip}"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    rec = pycolmap.triangulate_points(rec, database, work / "images", out)
    print(f"--arkit-only {clip}: {rec.num_reg_images()} ARKit-posed images, {rec.num_points3D()} triangulated points"
          f" (written to {out})")
    return rec


def starter_frame(rec: pycolmap.Reconstruction, floor_y: float) -> dict:
    """frame.json for the owner to edit: yaw 0, origin at the mean camera x/z, crop box = cameras +- 3 m."""
    c = np.array(list(camera_centres(rec).values()))
    origin = [round(float(c[:, 0].mean()), 3), round(float(c[:, 2].mean()), 3)]
    c_r = poses.apply(poses.renderer_from_aligned(0.0, origin, floor_y), c)
    return {
        "yaw_deg": 0.0,
        "origin_xz": origin,
        "floor_y": "auto",
        "crop_box": {"min": [round(float(v), 2) for v in c_r.min(axis=0) - CROP_MARGIN_M],
                     "max": [round(float(v), 2) for v in c_r.max(axis=0) + CROP_MARGIN_M]},
        "checks": [],
    }


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--work", required=True, type=Path)
    ap.add_argument("--init-frame", action="store_true", help="write a starter W/frame.json (must not exist yet)")
    ap.add_argument("--arkit-only", metavar="CLIP", help="pose CLIP from ARKit alone instead of from SfM")
    args = ap.parse_args(argv)
    work = args.work.resolve()
    frame_path = work / "frame.json"
    if args.init_frame and frame_path.exists():
        die(f"{frame_path} exists; edit it and run without --init-frame, or delete it to start over")
    if not args.init_frame and not frame_path.exists():
        die(f"{frame_path} missing; run once with --init-frame")

    # The model and the per-world Sim(3)s.
    frames = posed_frames(work)
    if args.arkit_only:
        rec = arkit_only_model(work, args.arkit_only)
        world = frames[next(iter(camera_centres(rec)))]["world_id"]
        worlds = {world: {"M": np.eye(4), "scale": 1.0, "R": np.eye(3), "pairs": rec.num_reg_images(),
                          "inliers": rec.num_reg_images(), "inlier_ratio": 1.0, "rms_inlier_m": 0.0}}
    else:
        model = work / "colmap" / "sparse" / "0"
        if not (model / "images.bin").exists():
            die(f"{model} missing; run sfm.py first")
        rec = pycolmap.Reconstruction(model)
        print(f"read {model}: {rec.num_reg_images()} images, {rec.num_points3D()} points")
        sfm_centres = camera_centres(rec)
        by_world: dict[str, list[str]] = {}
        for name in sfm_centres:
            if name in frames:
                by_world.setdefault(frames[name]["world_id"], []).append(name)
        worlds = {}
        for world, names in sorted(by_world.items()):
            if len(names) < 3:
                print(f"  world {world}: only {len(names)} registered frames, skipped")
                continue
            fit = fit_world(np.array([sfm_centres[n] for n in names]), np.array([frames[n]["T"][:3, 3] for n in names]))
            if fit is None:
                print(f"  world {world}: Sim(3) estimation failed, skipped")
                continue
            worlds[world] = fit
        if not worlds:
            die("no ARKit world has 3+ registered frames with poses; nothing gives this model a metric, upright frame")
    print(f"read {len(frames)} posed frames from {work / 'arkit'}")

    # Reference world, and how the other worlds agree with it.
    ref = max(worlds, key=lambda w: worlds[w]["inliers"])
    M_ref = worlds[ref]["M"]
    for world, fit in worlds.items():
        fit["scale_vs_ref"] = fit["scale"] / worlds[ref]["scale"]
        # +Y of this world, carried SfM-ward and then into the reference world.
        fit["gravity_vs_ref_deg"] = angle_deg(worlds[ref]["R"] @ fit["R"].T @ UP, UP)
        print(f"  world {world}{' (reference)' if world == ref else ''}: {fit['inliers']}/{fit['pairs']} inliers "
              f"(RMS {fit['rms_inlier_m'] * 100:.1f} cm), scale {fit['scale']:.5f} ({fit['scale_vs_ref']:.4f} x ref), "
              f"gravity {fit['gravity_vs_ref_deg']:.2f} deg")
    rec.transform(pycolmap.Sim3d(M_ref[:3, :]))

    # Floor, from sparse points well below the cameras.
    centres = np.array(list(camera_centres(rec).values()))
    xyz = np.array([p.xyz for p in rec.points3D.values()]) if rec.num_points3D() else np.zeros((0, 3))
    below = xyz[xyz[:, 1] < np.median(centres[:, 1]) - FLOOR_BELOW_CAMERAS_M]
    floor = fit_floor(below)
    if floor:
        print(f"  floor: y = {floor['floor_y']:.3f} m (aligned frame), RMS {floor['rms_m'] * 100:.1f} cm, "
              f"tilt {floor['tilt_deg']:.2f} deg, {floor['inliers']}/{floor['candidates']} points")

    if args.init_frame:
        if not floor:
            die("no floor plane found below the cameras; write frame.json by hand with a numeric floor_y")
        write_json(frame_path, starter_frame(rec, floor["floor_y"]))
        print(f"wrote {frame_path} (starter: edit yaw_deg, origin_xz, crop_box and checks, then re-run)")
    frame = read_json(frame_path)
    if frame["floor_y"] == "auto":
        if not floor:
            die("frame.json floor_y is 'auto' but no floor plane was found; set floor_y to a number")
        floor_y = floor["floor_y"]
    else:
        floor_y = float(frame["floor_y"])

    M_renderer = poses.renderer_from_aligned(frame["yaw_deg"], frame["origin_xz"], floor_y)
    rec.transform(pycolmap.Sim3d(M_renderer[:3, :]))

    # Tape checks: distance between two cameras, in the final frame.
    final = camera_centres(rec)
    checks = []
    for c in frame.get("checks", []):
        if c["a_image"] not in final or c["b_image"] not in final:
            checks.append({**c, "error": "image not registered"})
            continue
        d = float(np.linalg.norm(final[c["a_image"]] - final[c["b_image"]]))
        checks.append({**c, "measured_m": round(d, 4), "error_pct": round(100 * (d - c["metres"]) / c["metres"], 2)})

    out = work / "sparse" / "0"
    shutil.rmtree(work / "sparse", ignore_errors=True)
    out.mkdir(parents=True)
    rec.write(out)
    print(f"wrote {out} ({rec.num_reg_images()} images, {rec.num_points3D()} points, renderer frame)")

    def rounded(M):
        return np.round(M, 9).tolist()

    report = {
        "reference_world": ref,
        "worlds": {w: {k: v for k, v in f.items() if k not in ("M", "R")} | {"sfm_to_world": rounded(f["M"])}
                   for w, f in worlds.items()},
        "arkit_only": args.arkit_only,
        "floor": floor,
        "floor_y_used": floor_y,
        "frame": frame,
        "checks": checks,
        # Each matrix maps the previous frame's coordinates into the next one (column vectors).
        "transform_chain": [
            {"from": "sfm" if not args.arkit_only else f"arkit:{ref}", "to": f"arkit:{ref}", "matrix": rounded(M_ref)},
            {"from": f"arkit:{ref}", "to": "renderer", "matrix": rounded(M_renderer)},
        ],
        "sfm_to_renderer": rounded(M_renderer @ M_ref),
    }
    write_report(work, "align", report)

    print("Worked if:")
    for w, f in worlds.items():
        check(f["inlier_ratio"] >= 0.8, f"world {w}: inlier ratio {f['inlier_ratio']:.0%} >= 80%")
    spread = max(f["scale_vs_ref"] for f in worlds.values()) - min(f["scale_vs_ref"] for f in worlds.values())
    check(spread < 0.02, f"scale spread across {len(worlds)} world(s) {spread:.2%} < 2%")
    if floor:
        check(floor["rms_m"] < 0.02, f"floor RMS {floor['rms_m'] * 100:.1f} cm < 2 cm")
        # ARKit's gravity and the fitted floor should agree; a tilted fit usually means too few floor points.
        check(floor["tilt_deg"] < FLOOR_LEVEL_DEG,
              f"floor level with gravity: tilt {floor['tilt_deg']:.1f} deg < {FLOOR_LEVEL_DEG} deg ({floor['inliers']} points)")
    else:
        check(False, "floor plane found")
    for c in checks:
        if "error_pct" in c:
            check(abs(c["error_pct"]) < 2, f"tape '{c['label']}': {c['measured_m']} m vs {c['metres']} m ({c['error_pct']:+.1f}%)")
        else:
            check(False, f"tape '{c['label']}': {c['error']}")
    if not checks:
        print("  (no tape checks in frame.json yet)")


if __name__ == "__main__":
    main()
