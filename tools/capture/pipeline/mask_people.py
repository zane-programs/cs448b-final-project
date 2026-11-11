# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "opencv-python-headless"]
# ///
"""Stage 5: mask people in every training frame and black them out; then a person reviews every frame.

Nothing leaves the laptop until this stage is reviewed (farmshare/upload.sh checks).

    uv run tools/capture/pipeline/mask_people.py --work W [--strict] [--force]   # mask, then write the review sheets
    uv run tools/capture/pipeline/mask_people.py --work W --drop NAME [NAME ...]  # remove frames with a missed person
    uv run tools/capture/pipeline/mask_people.py --work W --reviewed              # record that every sheet was looked at
    uv run tools/capture/pipeline/mask_people.py --work W --check-reviewed        # what upload.sh runs

Masking runs tools/personmask (Apple Vision; compiled with swiftc on first use) on frames without a mask:
- W/masks/<clip>/<name>.jpg.png: white = keep, black = person dilated by 15 px (the name COLMAP's mask_path, Brush
  and the gsplat patch look for); person pixels in W/images/ are overwritten with black.
- Default (gated): a frame is masked only if Vision also finds a body box or a face in it, because the mask requests
  alone hallucinate people on pipes and blank walls. A person both detectors miss gets no mask.
- --strict: every frame goes to the mask requests. Use it for any clip shot while people were around: a lost patch
  of blank wall is the cheaper error. To redo a clip strictly: extract_frames.py --only CLIP, then --strict.
- Frames that already have a mask are skipped (their people are already black); --force redoes them.
- ARKit frames are shown to Vision upright, using the gravity direction from their pose.

Review: W/reports/mask_review/NNN.jpg shows every frame in capture order, upright, masked area tinted red. Look for
any person not covered; --drop the frames that show one (image and mask deleted; re-run sfm.py afterwards), or redo
the clip with --strict. Then --reviewed writes W/reports/mask_review_ok.json (date and frame count); it goes stale
when any image or mask changes or a frame is added or dropped.

What this can promise: every frame was through Vision and was seen by a person before upload. What it cannot:
that Vision found every person, or that the reviewer noticed every miss. The review sheets are the safeguard.

Writes W/reports/masks.json (per frame: masked share, gated or strict, Vision's method; frames dropped by hand).
"""
import argparse
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np

import poses
from common import die, read_json, write_json, write_report

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "tools" / "personmask.swift"
BINARY = HERE / "tools" / "personmask"  # git-ignored
DILATE_PX = 15
JPEG_QUALITY = 95
SHEET_COLUMNS, SHEET_ROWS = 10, 8  # 80 frames per review sheet
CELL_W, CELL_H, LABEL_H = 256, 192, 20


def personmask_binary() -> Path:
    if BINARY.exists() and BINARY.stat().st_mtime >= SOURCE.stat().st_mtime:
        return BINARY
    cmd = ["swiftc", "-O", str(SOURCE), "-o", str(BINARY)]
    print("compiling: " + " ".join(cmd))
    if subprocess.run(cmd).returncode != 0:
        die("swiftc failed to compile tools/personmask.swift (needs Xcode command-line tools, macOS 14+)")
    return BINARY


def orientations(work: Path) -> dict[str, int]:
    """Image name -> EXIF orientation that stands it upright. Only posed frames know which way is up."""
    out = {}
    for path in sorted((work / "arkit").glob("*.json")):
        for f in read_json(path)["frames"]:
            out[f["name"]] = poses.upright_orientation(poses.matrix_from_row_major(f["T_world_cam"]))
    return out


def frame_names(work: Path) -> list[str]:
    """Every training frame, in capture order: <clip>/<name>.jpg sorts by clip, then by the zero-padded frame name."""
    return sorted(str(p.relative_to(work / "images")) for p in (work / "images").rglob("*.jpg"))


def mask_path(work: Path, name: str) -> Path:
    return work / "masks" / (name + ".png")


def load_report(work: Path) -> dict:
    path = work / "reports" / "masks.json"
    report = read_json(path) if path.exists() else {}
    return {"frames": report.get("frames", {}), "dropped_by_hand": report.get("dropped_by_hand", [])}


def save_report(work: Path, report: dict) -> None:
    """masks.json keeps one entry per frame still on disk, plus the frames dropped by hand."""
    names = frame_names(work)
    frames = {n: report["frames"][n] for n in names if n in report["frames"]}
    per_clip = {}
    for n, f in frames.items():
        c = per_clip.setdefault(n.split("/")[0], {"frames": 0, "frames_with_people": 0, "strict": 0})
        c["frames"] += 1
        c["frames_with_people"] += f["fraction"] > 0
        c["strict"] += f["mode"] == "strict"
    write_report(work, "masks", {"per_clip": per_clip, "frames": frames,
                                 "dropped_by_hand": sorted(set(report["dropped_by_hand"]))})


def run_personmask(work: Path, todo: list[str], strict: bool) -> dict[str, dict]:
    """Mask `todo`; return {name: {fraction, mode, method}}."""
    upright = orientations(work)
    raw_dir = work / "masks_raw"  # personmask output before dilation; overwritten each run
    command = [str(personmask_binary()), str(work / "images"), str(raw_dir)] + (["--strict"] if strict else [])
    lines = "".join(f"{n}\t{upright.get(n, 1)}\n" for n in todo)
    result = subprocess.run(command, input=lines, text=True, capture_output=True)
    if result.returncode != 0:
        die(f"personmask failed: {result.stderr.strip()[:300]}")
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * DILATE_PX + 1, 2 * DILATE_PX + 1))
    done = {}
    for line in result.stdout.splitlines():
        name, _, method = line.split("\t")
        if method == "error":
            die(f"personmask could not process {name}: {result.stderr.strip()[:300]}")
        person = cv2.imread(str(raw_dir / (name + ".png")), cv2.IMREAD_GRAYSCALE) < 128
        person = cv2.dilate(person.astype(np.uint8), kernel) > 0
        mask_path(work, name).parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(mask_path(work, name)), np.where(person, 0, 255).astype(np.uint8))
        if person.any():
            img = cv2.imread(str(work / "images" / name))
            img[person] = 0
            cv2.imwrite(str(work / "images" / name), img, [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY])
        done[name] = {"fraction": round(float(person.mean()), 5), "mode": "strict" if strict else "gated",
                      "method": method}
    return done


def sheet_pages(names: list[str], per_sheet: int = SHEET_COLUMNS * SHEET_ROWS) -> list[list[str]]:
    """Review sheets: every frame exactly once, in capture order, `per_sheet` to a page."""
    ordered = sorted(names)
    return [ordered[i:i + per_sheet] for i in range(0, len(ordered), per_sheet)]


def thumbnail(work: Path, name: str, orientation: int) -> np.ndarray:
    """One review cell: the frame upright and letterboxed, masked area tinted red, its name underneath."""
    img = cv2.imread(str(work / "images" / name))
    keep_path = mask_path(work, name)
    if keep_path.exists():
        keep = cv2.imread(str(keep_path), cv2.IMREAD_GRAYSCALE)
        img[keep < 128] = (0.4 * img[keep < 128] + [0, 0, 150]).astype(np.uint8)
    turn = {3: cv2.ROTATE_180, 6: cv2.ROTATE_90_CLOCKWISE, 8: cv2.ROTATE_90_COUNTERCLOCKWISE}.get(orientation)
    if turn is not None:
        img = cv2.rotate(img, turn)
    s = min(CELL_W / img.shape[1], CELL_H / img.shape[0])
    img = cv2.resize(img, (max(1, round(img.shape[1] * s)), max(1, round(img.shape[0] * s))),
                     interpolation=cv2.INTER_AREA)
    cell = np.full((CELL_H + LABEL_H, CELL_W, 3), 40, np.uint8)
    y, x = (CELL_H - img.shape[0]) // 2, (CELL_W - img.shape[1]) // 2
    cell[y:y + img.shape[0], x:x + img.shape[1]] = img
    label = name if len(name) <= 34 else ".." + name[-32:]  # keep the frame name; long session ids lose their start
    cv2.putText(cell, label, (4, CELL_H + 14), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1)
    return cell


def write_review_sheets(work: Path) -> list[Path]:
    """Replace W/reports/mask_review/ with sheets of every frame now on disk."""
    out_dir = work / "reports" / "mask_review"
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.jpg"):
        old.unlink()
    upright = orientations(work)
    written = []
    for page, names in enumerate(sheet_pages(frame_names(work)), start=1):
        cells = [thumbnail(work, n, upright.get(n, 1)) for n in names]
        cells += [np.zeros_like(cells[0])] * (-len(cells) % SHEET_COLUMNS)
        rows = [np.hstack(cells[i:i + SHEET_COLUMNS]) for i in range(0, len(cells), SHEET_COLUMNS)]
        path = out_dir / f"{page:03d}.jpg"
        cv2.imwrite(str(path), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 85])
        written.append(path)
    print(f"wrote {len(written)} review sheet(s) to {out_dir}")
    return written


def drop_frames(work: Path, names: list[str], report: dict) -> None:
    """Remove frames that show a missed person: image and mask deleted, listed as dropped by hand."""
    for name in names:
        image = work / "images" / name
        if not image.exists():
            die(f"no frame {name} in {work / 'images'} (names look like <clip>/<name>.jpg, as on the sheets)")
        image.unlink()
        mask_path(work, name).unlink(missing_ok=True)
        report["dropped_by_hand"].append(name)
        print(f"dropped {name}")


def review_status(work: Path) -> tuple[bool, str]:
    """Is there a review marker that still covers every frame and mask on disk? (ok, reason)"""
    names = frame_names(work)
    unmasked = [n for n in names if not mask_path(work, n).exists()]
    if not names:
        return False, f"no frames in {work / 'images'}"
    if unmasked:
        return False, f"{len(unmasked)} frame(s) have no mask, e.g. {unmasked[0]}: run mask_people.py --work {work}"
    marker_path = work / "reports" / "mask_review_ok.json"
    if not marker_path.exists():
        return False, f"masks not reviewed: look at {work / 'reports' / 'mask_review'}, then run mask_people.py --work {work} --reviewed"
    marker = read_json(marker_path)
    newest = max(p.stat().st_mtime for n in names for p in (work / "images" / n, mask_path(work, n)))
    if marker["frames"] != len(names) or newest > marker["reviewed_at_epoch"]:
        return False, (f"frames or masks changed since the review of {marker['reviewed_at']}: look at the sheets again, "
                       f"then run mask_people.py --work {work} --reviewed")
    return True, f"{len(names)} frames, all masked, reviewed {marker['reviewed_at']}"


def mark_reviewed(work: Path) -> None:
    names = frame_names(work)
    unmasked = [n for n in names if not mask_path(work, n).exists()]
    if not names or unmasked:
        die(f"{len(unmasked)} frame(s) have no mask; run mask_people.py --work {work} first")
    now = time.time()
    marker = {"reviewed_at": datetime.fromtimestamp(now, timezone.utc).isoformat(timespec="seconds"),
              "reviewed_at_epoch": now, "frames": len(names)}
    write_json(work / "reports" / "mask_review_ok.json", marker)
    print(f"wrote {work / 'reports' / 'mask_review_ok.json'}: {len(names)} frames reviewed at {marker['reviewed_at']}")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--work", required=True, type=Path)
    ap.add_argument("--strict", action="store_true", help="mask every frame, without the person gate")
    ap.add_argument("--force", action="store_true", help="redo frames that already have a mask")
    ap.add_argument("--drop", nargs="+", metavar="NAME", help="remove these frames (a person the masks missed)")
    ap.add_argument("--reviewed", action="store_true", help="record that every review sheet was looked at")
    ap.add_argument("--check-reviewed", action="store_true", help="exit 0 only if the review covers every frame")
    args = ap.parse_args(argv)
    work = args.work.resolve()

    if args.check_reviewed:
        ok, reason = review_status(work)
        print(("ok: " if ok else "NOT REVIEWED: ") + reason)
        raise SystemExit(0 if ok else 1)
    if args.reviewed:
        mark_reviewed(work)
        return

    report = load_report(work)
    if args.drop:
        drop_frames(work, args.drop, report)
        save_report(work, report)
        write_review_sheets(work)
        print("Next: re-run sfm.py (the model still holds the dropped frames), look at the sheets again, then --reviewed.")
        return

    names = frame_names(work)
    if not names:
        die(f"no frames in {work / 'images'}; run extract_frames.py first")
    todo = [n for n in names if args.force or not mask_path(work, n).exists()]
    print(f"read {len(names)} frames from {work / 'images'}; {len(todo)} to mask "
          f"({'strict: every frame' if args.strict else 'gated: only frames where Vision finds a body or face'})")
    if todo:
        report["frames"].update(run_personmask(work, todo, args.strict))
        print(f"wrote {len(todo)} masks to {work / 'masks'}")
    for n in names:  # masks from before masks.json kept per-frame records
        if n not in report["frames"]:
            keep = cv2.imread(str(mask_path(work, n)), cv2.IMREAD_GRAYSCALE)
            report["frames"][n] = {"fraction": round(float((keep < 128).mean()), 5), "mode": "unknown", "method": None}
    save_report(work, report)
    write_review_sheets(work)

    by_clip = {}
    for n in names:
        f = report["frames"][n]
        c = by_clip.setdefault(n.split("/")[0], [0, 0])
        c[0] += 1
        c[1] += f["fraction"] > 0
    for clip, (total, people) in by_clip.items():
        print(f"  {clip}: {people}/{total} frames masked")
    print(f"Next: look at every sheet in {work / 'reports' / 'mask_review'} for a person not tinted red. Drop such "
          f"frames with --drop, or redo the clip with --strict; then run --reviewed. Uploads refuse until then.")


if __name__ == "__main__":
    main()
