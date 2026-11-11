# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "opencv-python-headless"]
# ///
"""Stage 5: mask people in every training frame and black them out, before anything is uploaded.

    uv run capture/pipeline/mask_people.py --work W [--force]

Runs tools/personmask (Apple Vision; compiled with swiftc on first use) on W/images/, then:
- W/masks/<clip>/<name>.jpg.png: white = keep, black = person dilated by 15 px. This is the name COLMAP's
  mask_path, Brush and the gsplat patch all look for.
- Person pixels in W/images/ are overwritten with black (the JPEG is rewritten only when it contains a person).
Frames that already have a mask are skipped (their people are already black, so a second pass would find less);
--force redoes everything (re-run extract_frames.py first).
ARKit frames are shown to Vision upright, using the gravity direction from their pose.

Writes W/reports/masks.json and W/reports/mask_contact.jpg (the 10 frames with the largest masked share).
Worked if: the report lists the frames with people, and the contact sheet shows people covered, nothing else.
"""
import argparse
import subprocess
from pathlib import Path

import cv2
import numpy as np

import poses
from common import die, read_json, write_report

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "tools" / "personmask.swift"
BINARY = HERE / "tools" / "personmask"  # git-ignored
DILATE_PX = 15
JPEG_QUALITY = 95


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


def contact_sheet(work: Path, rows: list[tuple[str, float]], out: Path) -> None:
    tiles = []
    for name, _ in rows:
        img = cv2.imread(str(work / "images" / name))
        keep = cv2.imread(str(work / "masks" / (name + ".png")), cv2.IMREAD_GRAYSCALE)
        img[keep < 128] = (0.5 * img[keep < 128] + [0, 0, 127]).astype(np.uint8)  # masked area tinted red
        h = 240
        tile = cv2.resize(img, (round(img.shape[1] * h / img.shape[0]), h))
        cv2.putText(tile, name, (6, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)
        tiles.append(tile)
    if not tiles:
        return
    width = max(t.shape[1] for t in tiles)
    tiles = [np.pad(t, ((0, 0), (0, width - t.shape[1]), (0, 0))) for t in tiles]
    while len(tiles) % 2:
        tiles.append(np.zeros_like(tiles[0]))
    grid = np.vstack([np.hstack(tiles[i:i + 2]) for i in range(0, len(tiles), 2)])
    cv2.imwrite(str(out), grid, [cv2.IMWRITE_JPEG_QUALITY, 85])
    print(f"wrote {out}")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--work", required=True, type=Path)
    ap.add_argument("--force", action="store_true", help="redo frames that already have a mask")
    args = ap.parse_args(argv)
    work = args.work.resolve()

    images = sorted(str(p.relative_to(work / "images")) for p in (work / "images").rglob("*.jpg"))
    if not images:
        die(f"no frames in {work / 'images'}; run extract_frames.py first")
    todo = [n for n in images if args.force or not (work / "masks" / (n + ".png")).exists()]
    print(f"read {len(images)} frames from {work / 'images'}; {len(todo)} without a mask")

    upright = orientations(work)
    raw_dir = work / "masks_raw"  # personmask output before dilation; overwritten each run
    fractions = {}
    if todo:
        binary = personmask_binary()
        lines = "".join(f"{n}\t{upright.get(n, 1)}\n" for n in todo)
        result = subprocess.run([str(binary), str(work / "images"), str(raw_dir)], input=lines, text=True,
                                capture_output=True)
        if result.returncode != 0:
            die(f"personmask failed: {result.stderr.strip()[:300]}")
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * DILATE_PX + 1, 2 * DILATE_PX + 1))
        for line in result.stdout.splitlines():
            name, fraction, method = line.split("\t")
            if method == "error":
                die(f"personmask could not process {name}: {result.stderr.strip()[:300]}")
            person = cv2.imread(str(raw_dir / (name + ".png")), cv2.IMREAD_GRAYSCALE) < 128
            person = cv2.dilate(person.astype(np.uint8), kernel) > 0
            keep = np.where(person, 0, 255).astype(np.uint8)
            out = work / "masks" / (name + ".png")
            out.parent.mkdir(parents=True, exist_ok=True)
            cv2.imwrite(str(out), keep)
            if person.any():
                img = cv2.imread(str(work / "images" / name))
                img[person] = 0
                cv2.imwrite(str(work / "images" / name), img, [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY])
            fractions[name] = float(person.mean())
        print(f"wrote {len(fractions)} masks to {work / 'masks'}")

    # Report over all frames, including ones masked by an earlier run.
    for n in images:
        if n not in fractions:
            keep = cv2.imread(str(work / "masks" / (n + ".png")), cv2.IMREAD_GRAYSCALE)
            fractions[n] = float((keep < 128).mean())
    per_clip = {}
    for n, f in fractions.items():
        c = per_clip.setdefault(n.split("/")[0], {"frames": 0, "frames_with_people": 0, "mean_mask_fraction": 0.0})
        c["frames"] += 1
        c["frames_with_people"] += f > 0
        c["mean_mask_fraction"] += f
    for c in per_clip.values():
        c["mean_mask_fraction"] = round(c["mean_mask_fraction"] / c["frames"], 4)
    top = sorted(((n, f) for n, f in fractions.items() if f > 0), key=lambda x: -x[1])[:10]
    contact_sheet(work, top, work / "reports" / "mask_contact.jpg")
    write_report(work, "masks", {"per_clip": per_clip,
                                 "frames_with_people": {n: round(f, 4) for n, f in sorted(fractions.items()) if f > 0}})
    for clip, c in per_clip.items():
        print(f"  {clip}: {c['frames_with_people']}/{c['frames']} frames with people, "
              f"mean masked share {c['mean_mask_fraction']:.2%}")
    print("Worked if: the counts match what you remember of the capture, and reports/mask_contact.jpg shows people "
          "covered in red and nothing else." if top else "Worked if: no people were expected in this capture.")


if __name__ == "__main__":
    main()
