# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "pycolmap==4.2.1"]
# ///
"""Stage 3: list every clip and its poses, so later stages never read raw/ layouts again.

    uv run tools/capture/pipeline/ingest.py --work W raw/<session_id> raw/<session_id> raw/splatking/<name>.zip ...

Inputs, by kind:
  arkit      an AFDCCapture ARKit session folder (session.json with mode "arkit", frames.jsonl, images/)
  dual_lens  an AFDCCapture dual-lens session folder; becomes two clips, <session_id>_wide and _ultrawide
  splatking  a Gaussian SplatKing export .zip (unzipped to W/splatking/<name>/); its COLMAP model, if any,
             is treated as a posed clip in an unknown metric frame (§1.5)
  images     any other folder of photos (no poses). Not in the spec; used for public test sets.

Writes W/clips.json (one entry per clip), W/arkit/<clip>.json (per frame: name, K scaled to the training size,
T_world_cam, world_id) for posed clips, and W/reports/ingest.json.
Worked if: clips.json lists every clip with the right kind, and every posed frame's image exists.
"""
import argparse
import json
import zipfile
from pathlib import Path

import numpy as np

import poses
from common import die, read_json, training_size, write_json, write_report

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png"}


def arkit_clip(src: Path, session: dict) -> tuple[dict, dict]:
    """One ARKit session -> (clips.json entry, arkit/<clip>.json)."""
    clip = session["session_id"]
    world_id = (session.get("arkit") or {}).get("world_id")
    if not world_id:
        die(f"{src}/session.json has no arkit.world_id")
    lines = (src / "frames.jsonl").read_text().splitlines() if (src / "frames.jsonl").exists() else []
    frames = []
    for n, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            f = json.loads(line)
        except json.JSONDecodeError:
            # The app appends line by line; a crash can leave a torn last line. Anything else is an error.
            if n == len(lines):
                print(f"  warning: {src.name}/frames.jsonl: ignoring a torn last line")
                continue
            die(f"{src}/frames.jsonl line {n} is not JSON")
        if not (src / f["image"]).exists():
            die(f"{src}/{f['image']} listed in frames.jsonl but missing")
        T = poses.matrix_from_row_major(f["T_world_cam"])  # validates 16 floats
        w, h = f["w"], f["h"]
        tw, th = training_size(w, h)
        frames.append({
            "name": f"{clip}/{Path(f['image']).stem}.jpg",  # COLMAP image name: <clip>/<name>.jpg
            "source": f["image"],
            "t": f["t"],
            "source_size": [w, h],
            "size": [tw, th],
            "K": poses.scale_intrinsics(f["K"], tw / w, th / h),
            "T_world_cam": T.reshape(-1).tolist(),
            "tracking": f.get("tracking", "normal"),
            "world_id": world_id,
        })
    if not frames:
        die(f"{src}: no frames in frames.jsonl")
    entry = {"clip": clip, "kind": "arkit", "source": str(src), "session_id": clip,
             "zone": session.get("zone"), "world_id": world_id, "frames": len(frames)}
    return entry, {"clip": clip, "world_id": world_id, "frames": frames}


def dual_lens_clips(src: Path, session: dict) -> list[dict]:
    clips = []
    for stream in (session.get("dual_lens") or {}).get("streams", []):
        video = src / stream["file"]
        if not video.exists():
            die(f"{video} listed in session.json but missing")
        clips.append({"clip": f"{session['session_id']}_{stream['lens']}", "kind": "dual_lens", "source": str(src),
                      "video": str(video), "lens": stream["lens"], "session_id": session["session_id"],
                      "zone": session.get("zone"), "world_id": None})
    if not clips:
        die(f"{src}/session.json lists no dual_lens.streams")
    return clips


def find_colmap_model(root: Path) -> Path | None:
    for cams in sorted(root.rglob("cameras.bin")) + sorted(root.rglob("cameras.txt")):
        return cams.parent
    return None


def splatking_clip(zip_path: Path, work: Path) -> tuple[dict, dict | None]:
    """SplatKing zip -> clip. Its COLMAP world frame is unknown [U]: we use its camera centres only as a scale
    reference (align.py) and check its up axis against the floor fit; nothing assumes it is gravity-aligned."""
    import pycolmap

    clip = zip_path.stem
    out = work / "splatking" / clip
    if not out.exists():
        with zipfile.ZipFile(zip_path) as z:
            z.extractall(out)
    images = {p.name: p for p in sorted(out.rglob("*")) if p.suffix.lower() in IMAGE_SUFFIXES}
    if not images:
        die(f"{zip_path}: no images inside")
    entry = {"clip": clip, "kind": "splatking", "source": str(out), "session_id": clip, "zone": None,
             "world_id": None, "image_files": [str(p.relative_to(out)) for p in images.values()]}
    model_dir = find_colmap_model(out)
    if model_dir is None:
        print(f"  {clip}: no COLMAP model in the zip; treated as unposed images")
        return entry, None
    rec = pycolmap.Reconstruction(str(model_dir))
    world_id = f"splatking:{clip}"
    frames = []
    for image in sorted(rec.images.values(), key=lambda im: im.name):
        if not image.has_pose or Path(image.name).name not in images:
            continue
        cam = rec.cameras[image.camera_id]
        fx, fy = cam.focal_length_x, cam.focal_length_y
        K = [fx, fy, cam.principal_point_x, cam.principal_point_y]
        pose = image.cam_from_world()
        T = poses.arkit_from_colmap(pose.rotation.matrix(), np.asarray(pose.translation))
        tw, th = training_size(cam.width, cam.height)
        stem = Path(image.name).stem
        frames.append({"name": f"{clip}/{stem}.jpg", "source": str(images[Path(image.name).name].relative_to(out)),
                       "t": None, "source_size": [cam.width, cam.height], "size": [tw, th],
                       "K": poses.scale_intrinsics(K, tw / cam.width, th / cam.height),
                       "T_world_cam": T.reshape(-1).tolist(), "tracking": "normal", "world_id": world_id})
    print(f"  {clip}: COLMAP model at {model_dir.relative_to(out)} with {len(frames)} posed images "
          f"(camera model {rec.cameras[next(iter(rec.cameras))].model_name}; distortion ignored for alignment)")
    entry["world_id"] = world_id
    entry["frames"] = len(frames)
    return entry, {"clip": clip, "world_id": world_id, "frames": frames}


def images_clip(src: Path, name: str) -> dict:
    files = [p for p in sorted(src.rglob("*")) if p.suffix.lower() in IMAGE_SUFFIXES]
    if not files:
        die(f"{src}: no session.json and no images; not a capture")
    return {"clip": name, "kind": "images", "source": str(src), "session_id": name, "zone": None,
            "world_id": None, "image_files": [str(p.relative_to(src)) for p in files]}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--work", required=True, type=Path)
    ap.add_argument("sources", nargs="+", type=Path, help="raw session folders, SplatKing zips, or image folders")
    args = ap.parse_args(argv)
    work = args.work.resolve()

    clips, posed = [], []
    for given in args.sources:
        src = given.resolve()
        print(f"read {src}")
        if src.suffix.lower() == ".zip":
            entry, arkit = splatking_clip(src, work)
            clips.append(entry)
            if arkit:
                posed.append(arkit)
        elif (src / "session.json").exists():
            session = read_json(src / "session.json")
            if session.get("schema_version") != 1:
                die(f"{src}/session.json: schema_version {session.get('schema_version')!r}, expected 1")
            if session["mode"] == "arkit":
                entry, arkit = arkit_clip(src, session)
                clips.append(entry)
                posed.append(arkit)
            elif session["mode"] == "dual_lens":
                clips.extend(dual_lens_clips(src, session))
            else:
                die(f"{src}/session.json: unknown mode {session['mode']!r}")
        elif src.is_dir():
            clips.append(images_clip(src, given.name))  # the name as given, even if it is a symlink
        else:
            die(f"{src} is neither a session folder, a .zip nor a folder of images")

    names = [c["clip"] for c in clips]
    if len(set(names)) != len(names):
        die(f"duplicate clip names: {sorted(n for n in names if names.count(n) > 1)}")

    write_json(work / "clips.json", {"clips": clips})
    print(f"wrote {work / 'clips.json'}")
    for arkit in posed:
        write_json(work / "arkit" / f"{arkit['clip']}.json", arkit)
        print(f"wrote {work / 'arkit' / (arkit['clip'] + '.json')} ({len(arkit['frames'])} posed frames)")

    print("\nclip                                          kind        world_id")
    for c in clips:
        print(f"  {c['clip']:44s} {c['kind']:11s} {c['world_id'] or '-'}")
    write_report(work, "ingest", {"clips": [{k: c.get(k) for k in ("clip", "kind", "world_id", "frames")}
                                            for c in clips]})
    print(f"Worked if: {len(clips)} clips above match what you pulled, with the right kinds.")


if __name__ == "__main__":
    main()
