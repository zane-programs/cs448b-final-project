# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "opencv-python-headless"]
# ///
"""Stage 2a: check one raw session from the phone before processing it (on-device checklist items 4 and 9, §2.8).

    uv run tools/capture/pipeline/check_session.py raw/<session_id> [--work W]

ARKit sessions: every listed file present; frame count matches session.json; EXIF exposure and ISO constant
(spread < 5%) and lens position constant, i.e. the camera lock held; depth PNG size; share of high-confidence depth;
tracking states; events.
Dual-lens sessions: both videos present; ffprobe codec, size, bitrate and frame count; frame CSV rows; both streams
the same length within one frame time.

Prints everything; with --work also writes W/reports/check_<session_id>.json. Exits non-zero only when the session
cannot be read at all; failed checks print as CHECK.
"""
import argparse
import json
import subprocess
from collections import Counter
from pathlib import Path

import cv2
import numpy as np

from common import check, die, read_json, write_report


def spread(values) -> float:
    """(max - min) / median: 0 when constant."""
    v = np.asarray([x for x in values if x is not None], dtype=float)
    return float((v.max() - v.min()) / np.median(v)) if len(v) and np.median(v) else 0.0


def check_arkit(src: Path, session: dict) -> dict:
    lines = [ln for ln in (src / "frames.jsonl").read_text().splitlines() if ln.strip()]
    frames = []
    for ln in lines:
        try:
            frames.append(json.loads(ln))
        except json.JSONDecodeError:
            print("  a frames.jsonl line is not JSON (torn last line after a crash?)")
    missing = [f[k] for f in frames for k in ("image", "depth", "confidence") if f.get(k) and not (src / f[k]).exists()]
    sizes = Counter((f["w"], f["h"]) for f in frames)
    depth = cv2.imread(str(src / frames[0]["depth"]), cv2.IMREAD_UNCHANGED) if frames and frames[0].get("depth") else None
    high = []
    for f in frames[::10]:
        if f.get("confidence"):
            conf = cv2.imread(str(src / f["confidence"]), cv2.IMREAD_UNCHANGED)
            high.append(float((conf == 2).mean()))
    events = Counter()
    if (src / "events.jsonl").exists():
        for ln in (src / "events.jsonl").read_text().splitlines():
            if ln.strip():
                events[json.loads(ln).get("event", "?")] += 1  # lines are {"t", "event", "detail"}
    r = {
        "frames": len(frames),
        "frames_kept_in_session_json": session["counts"]["frames_kept"],
        "missing_files": missing[:20],
        "missing_count": len(missing),
        "image_sizes": {f"{w}x{h}": n for (w, h), n in sizes.items()},
        "video_format": session["arkit"]["video_format"],
        "depth_semantic": session["arkit"].get("depth_semantic"),
        "depth_size": f"{depth.shape[1]}x{depth.shape[0]}" if depth is not None else None,
        "high_confidence_share": round(float(np.mean(high)), 3) if high else None,
        "exif_exposure_spread": round(spread(f.get("exif_exposure_s") for f in frames), 4),
        "exif_iso_spread": round(spread(f.get("exif_iso") for f in frames), 4),
        "lens_position_range": round(float(np.ptp([f.get("lens_position", 0) for f in frames])), 4) if frames else None,
        "tracking": dict(Counter(f.get("tracking", "?") for f in frames)),
        "world_id": session["arkit"]["world_id"],
        "counts": session["counts"],
        "warnings": session["warnings"],
        "stop_reason": session.get("stop_reason"),
        "events": dict(events),
    }
    print(f"  {r['frames']} frames (session.json says {r['frames_kept_in_session_json']}), images {r['image_sizes']}, "
          f"format {r['video_format']}, depth {r['depth_size']} ({r['depth_semantic']}), "
          f"high-confidence depth {r['high_confidence_share']}")
    print(f"  tracking {r['tracking']}, stop {r['stop_reason']}, counts {r['counts']}, events {r['events']}")
    print("Worked if:")
    check(r["missing_count"] == 0, f"all files present ({r['missing_count']} missing)")
    check(r["frames"] == r["frames_kept_in_session_json"], "frames.jsonl matches counts.frames_kept")
    check(r["exif_exposure_spread"] < 0.05, f"EXIF exposure constant (spread {r['exif_exposure_spread']:.1%} < 5%)")
    check(r["exif_iso_spread"] < 0.05, f"EXIF ISO constant (spread {r['exif_iso_spread']:.1%} < 5%)")
    check((r["lens_position_range"] or 0) < 0.01, f"lens position constant (range {r['lens_position_range']})")
    check(session["counts"]["dropped_queue"] == 0,
          f"no writer-queue stalls (dropped_queue = {session['counts']['dropped_queue']})")
    return r


def ffprobe(video: Path) -> dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=codec_name,width,height,bit_rate,nb_frames,duration,avg_frame_rate", "-of", "json",
                          str(video)], capture_output=True, text=True)
    if out.returncode != 0:
        die(f"ffprobe failed on {video}: {out.stderr.strip()[:200]}")
    return json.loads(out.stdout)["streams"][0]


def check_dual_lens(src: Path, session: dict) -> dict:
    """A lens that recorded nothing is absent from `streams`; `complete: false` means its writer failed, so the movie
    holds only its finished fragments and its frame CSV may list frames the movie lacks (§1.2, as built)."""
    r = {}
    streams = session["dual_lens"]["streams"]
    for stream in streams:
        video = src / stream["file"]
        if not video.exists():
            r[stream["lens"]] = {"missing": str(video)}
            continue
        p = ffprobe(video)
        csv = src / f"video_{stream['lens']}_frames.csv"
        rows = max(0, len(csv.read_text().splitlines()) - 1) if csv.exists() else None  # minus the header row
        r[stream["lens"]] = {"complete": stream.get("complete", True), "codec": p.get("codec_name"),
                             "size": f"{p.get('width')}x{p.get('height')}",
                             "bitrate_bps": int(p.get("bit_rate", 0) or 0), "frames": int(p.get("nb_frames", 0) or 0),
                             "duration_s": float(p.get("duration", 0) or 0), "csv_rows": rows,
                             "expected": f"{stream['width']}x{stream['height']} {stream['codec']} {stream['bitrate_bps']} bps"}
        print(f"  {stream['lens']}: {r[stream['lens']]}")
    print(f"  multicam formats: {session['dual_lens'].get('multicam_formats')}")
    print("Worked if:")
    check(len(streams) == 2, f"both lenses recorded ({', '.join(s['lens'] for s in streams) or 'none'})")
    for lens, s in r.items():
        check("missing" not in s, f"{lens} video present")
        if "missing" in s:
            continue
        check(s["complete"], f"{lens} movie complete" + ("" if s["complete"] else
              " (writer failed: frames are taken from the movie, the CSV's extra rows are ignored)"))
        check(s["codec"] == "hevc", f"{lens} is HEVC ({s['codec']})")
        if s["complete"]:
            check(s["csv_rows"] is not None and abs(s["csv_rows"] - s["frames"]) <= 1,
                  f"{lens} frame CSV rows {s['csv_rows']} = video frames {s['frames']}")
    complete = [s["duration_s"] for s in r.values() if s.get("complete")]
    if len(complete) == 2:
        fps = streams[0].get("fps", 30)
        check(abs(complete[0] - complete[1]) <= 1 / fps, f"equal durations {complete} (within one frame)")
    return r


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("session", type=Path, help="raw/<session_id>")
    ap.add_argument("--work", type=Path, help="also write W/reports/check_<session_id>.json")
    args = ap.parse_args(argv)
    src = args.session.resolve()
    session = read_json(src / "session.json")
    print(f"read {src} ({session['mode']}, zone {session.get('zone')}, {session.get('started_at_utc')} -> "
          f"{session.get('ended_at_utc')}, device {session.get('device')})")
    if session["mode"] == "arkit":
        result = check_arkit(src, session)
    elif session["mode"] == "dual_lens":
        result = check_dual_lens(src, session)
    else:
        die(f"unknown mode {session['mode']!r}")
    if args.work:
        write_report(args.work.resolve(), f"check_{session['session_id']}", result)


if __name__ == "__main__":
    main()
