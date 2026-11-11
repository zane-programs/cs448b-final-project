# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "opencv-python-headless"]
# ///
"""Stage 4: write training frames, W/images/<clip>/<name>.jpg, long edge 1920 px, JPEG quality 95.

    uv run tools/capture/pipeline/extract_frames.py --work W [--only CLIP]

- Posed frames (arkit, splatking) and plain images: drop frames whose sharpness (variance of the Laplacian) is below
  0.5 x the clip median, then resize to the size ingest.py chose (K was already scaled to it there).
- Video (dual_lens): ffmpeg samples 4 frames/s, then the sharpest frame of each 0.5 s window is kept.
Re-running rebuilds a clip's images/ and deletes its masks/ (they would no longer match).

Writes W/reports/frames.json. Worked if: kept and dropped counts look right per clip and the dropped share of
photo clips is under 30% (video clips drop half by design).
"""
import argparse
import shutil
import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np

from common import check, die, gentle_threads, read_json, training_size, write_report

JPEG_QUALITY = 95
SHARPNESS_FLOOR = 0.5  # x clip median
VIDEO_FPS = 4
WINDOW_FRAMES = 2  # 0.5 s at 4 frames/s


def sharpness(img: np.ndarray) -> float:
    return float(cv2.Laplacian(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var())


def read_image(path: Path, posed: bool) -> np.ndarray:
    # Posed frames: K describes the stored pixels, so EXIF orientation must not rotate them.
    flags = cv2.IMREAD_COLOR | (cv2.IMREAD_IGNORE_ORIENTATION if posed else 0)
    img = cv2.imread(str(path), flags)
    if img is None:
        die(f"cannot read {path}")
    return img


def write_frame(img: np.ndarray, size: tuple[int, int], out: Path) -> None:
    if (img.shape[1], img.shape[0]) != tuple(size):
        img = cv2.resize(img, tuple(size), interpolation=cv2.INTER_AREA)
    out.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out), img, [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY])


def photo_clip(clip: dict, work: Path) -> dict:
    """arkit / splatking / images: (source path, output name, training size) per frame, sharpness filter, resize."""
    src = Path(clip["source"])
    posed = clip["kind"] in ("arkit", "splatking")
    if posed and (work / "arkit" / f"{clip['clip']}.json").exists():
        frames = read_json(work / "arkit" / f"{clip['clip']}.json")["frames"]
        items = [(src / f["source"], f["name"], tuple(f["size"])) for f in frames]
    else:
        items = [(src / rel, f"{clip['clip']}/{Path(rel).stem}.jpg", None) for rel in clip["image_files"]]

    # Write every frame at the training size and score it there (so the threshold does not depend on the source
    # resolution), then delete the blurry ones: one read per frame, and only one frame in memory at a time.
    scores = {}
    for path, name, size in items:
        img = read_image(path, posed)
        size = size or training_size(img.shape[1], img.shape[0])
        small = cv2.resize(img, size, interpolation=cv2.INTER_AREA)
        scores[name] = sharpness(small)
        write_frame(small, size, work / "images" / name)
    median = float(np.median(list(scores.values())))
    dropped = [name for name, s in scores.items() if s < SHARPNESS_FLOOR * median]
    for name in dropped:
        (work / "images" / name).unlink()
    return {"kept": len(scores) - len(dropped), "dropped": len(dropped), "median_sharpness": round(median, 1)}


def video_clip(clip: dict, work: Path, threads: int | None) -> dict:
    # Frames come from the movie itself, never from its frame CSV: when a movie's writer failed (complete: false)
    # the CSV can list frames the movie does not hold.
    with tempfile.TemporaryDirectory() as tmp:
        cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", clip["video"], "-vf", f"fps={VIDEO_FPS}",
               "-q:v", "2", f"{tmp}/%06d.jpg"]
        if threads:
            cmd[1:1] = ["-threads", str(threads)]
        print("  " + " ".join(cmd))
        if subprocess.run(cmd).returncode != 0:
            die(f"ffmpeg failed on {clip['video']}")
        samples = sorted(Path(tmp).glob("*.jpg"))
        if not samples:
            die(f"ffmpeg produced no frames from {clip['video']}")
        kept = 0
        for w in range(0, len(samples), WINDOW_FRAMES):
            imgs = [read_image(p, posed=False) for p in samples[w:w + WINDOW_FRAMES]]
            best = max(imgs, key=sharpness)
            size = training_size(best.shape[1], best.shape[0])
            write_frame(best, size, work / "images" / clip["clip"] / f"{w // WINDOW_FRAMES:06d}.jpg")
            kept += 1
    return {"kept": kept, "dropped": len(samples) - kept, "sampled_fps": VIDEO_FPS}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--work", required=True, type=Path)
    ap.add_argument("--only", help="process just this clip")
    args = ap.parse_args(argv)
    work = args.work.resolve()
    threads = gentle_threads()  # GENTLE=1: 2 threads for OpenCV and ffmpeg
    if threads:
        cv2.setNumThreads(threads)

    clips = read_json(work / "clips.json")["clips"]
    if args.only:
        clips = [c for c in clips if c["clip"] == args.only] or die(f"no clip {args.only!r} in clips.json")
    report = {}
    for clip in clips:
        name = clip["clip"]
        print(f"read {name} ({clip['kind']}) from {clip.get('video') or clip['source']}")
        for sub in ("images", "masks"):
            shutil.rmtree(work / sub / name, ignore_errors=True)
        r = video_clip(clip, work, threads) if clip["kind"] == "dual_lens" else photo_clip(clip, work)
        r["kind"] = clip["kind"]
        r["dropped_share"] = round(r["dropped"] / max(1, r["kept"] + r["dropped"]), 3)
        report[name] = r
        print(f"  wrote {r['kept']} frames to {work / 'images' / name}  (dropped {r['dropped']})")

    write_report(work, "frames", report)
    print("Worked if:")
    for name, r in report.items():
        if r["kind"] == "dual_lens":
            check(r["kept"] > 0, f"{name}: {r['kept']} frames from video (1 per 0.5 s)")
        else:
            check(r["dropped_share"] < 0.30, f"{name}: dropped share {r['dropped_share']:.0%} < 30%")


if __name__ == "__main__":
    main()
