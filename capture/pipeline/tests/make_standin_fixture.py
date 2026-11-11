# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "opencv-python-headless"]
# ///
"""Writes tests/fixtures/standin_arkit_session/: a 3-frame ARKit session in the §1.1-§1.3 format.

Stand-in for the iOS lane's fake_arkit_session (written by the app's own SessionWriter); delete it once that lands.
The scene is ray-cast so images, depth and poses agree: a checkered floor 1.4 m below the start position and a wall
3 m ahead. Deterministic. Run from the repo root:

    uv run capture/pipeline/tests/make_standin_fixture.py
"""
import json
import shutil
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import poses  # noqa: E402

OUT = Path(__file__).resolve().parent / "fixtures" / "standin_arkit_session"
SESSION_ID = "20261112T061403Z_room-standin_arkit"
W, H = 640, 360  # image (16:9, like the 4K ARKit format)
DW, DH = 64, 48  # depth (4:3, like ARKit's 256x192)
K = [500.0, 500.0, 320.0, 180.0]
FLOOR_Y, WALL_Z = -1.4, -3.0


def pose(i: int) -> np.ndarray:
    yaw, pitch = np.radians(10.0 * i), np.radians(-10.0)
    Ry = np.array([[np.cos(yaw), 0, np.sin(yaw)], [0, 1, 0], [-np.sin(yaw), 0, np.cos(yaw)]])
    Rx = np.array([[1, 0, 0], [0, np.cos(pitch), -np.sin(pitch)], [0, np.sin(pitch), np.cos(pitch)]])
    T = np.eye(4)
    T[:3, :3] = Ry @ Rx
    T[:3, 3] = [0.3 * i, 0.05 * i, -0.25 * i * i]  # not on one line: a Sim(3) from camera centres needs that
    return T


def raycast(T: np.ndarray, k, w: int, h: int) -> tuple[np.ndarray, np.ndarray]:
    """Depth along the viewing axis (m) and a checker colour per pixel, hitting the floor or the wall."""
    fx, fy, cx, cy = k
    u, v = np.meshgrid(np.arange(w) + 0.5, np.arange(h) + 0.5)
    d_cv = np.stack([(u - cx) / fx, (v - cy) / fy, np.ones_like(u)], -1)  # OpenCV ray with z = 1
    R_cw, t_cw = poses.colmap_from_arkit(T)
    d_world = d_cv @ R_cw  # rows: R_cw.T @ d
    c = T[:3, 3]
    t_floor = np.where(d_world[..., 1] < 0, (FLOOR_Y - c[1]) / np.minimum(d_world[..., 1], -1e-9), np.inf)
    t_wall = np.where(d_world[..., 2] < 0, (WALL_Z - c[2]) / np.minimum(d_world[..., 2], -1e-9), np.inf)
    t = np.minimum(t_floor, t_wall)
    hit = c + d_world * t[..., None]
    checker = ((np.floor(hit[..., 0] * 4) + np.floor(hit[..., 1] * 4) + np.floor(hit[..., 2] * 4)) % 2).astype(bool)
    colour = np.where(t_floor < t_wall, 1, 0)[..., None] * [40, 120, 200] + (1 - np.where(t_floor < t_wall, 1, 0))[..., None] * [200, 180, 150]
    colour = np.where(checker[..., None], colour, colour * 0.5).astype(np.uint8)
    return t, colour  # t is the depth along the viewing axis because the ray has z = 1


def main() -> None:
    shutil.rmtree(OUT, ignore_errors=True)
    for sub in ("images", "depth", "confidence"):
        (OUT / sub).mkdir(parents=True)
    k_depth = poses.scale_intrinsics(K, DW / W, DH / H)
    lines = []
    for i in range(3):
        T = pose(i)
        _, colour = raycast(T, K, W, H)
        cv2.imwrite(str(OUT / f"images/{i:06d}.jpg"), colour, [cv2.IMWRITE_JPEG_QUALITY, 90])
        depth, _ = raycast(T, k_depth, DW, DH)
        cv2.imwrite(str(OUT / f"depth/{i:06d}.png"), np.clip(np.round(depth * 1000), 0, 65535).astype(np.uint16))
        cv2.imwrite(str(OUT / f"confidence/{i:06d}.png"), np.full((DH, DW), 2, np.uint8))
        lines.append({"i": i, "t": 81234.5 + 0.4 * i, "image": f"images/{i:06d}.jpg", "depth": f"depth/{i:06d}.png",
                      "confidence": f"confidence/{i:06d}.png", "w": W, "h": H, "K": K,
                      "T_world_cam": [round(float(x), 9) for x in T.reshape(-1)], "tracking": "normal",
                      "exposure_s": 0.008333, "iso": 640, "lens_position": 0.82, "wb_gains": [2.01, 1.0, 1.73],
                      "exif_exposure_s": 0.008333, "exif_iso": 640, "speed_m_s": 0.41, "angular_deg_s": 12.0,
                      "sharpness": 183.2})
    (OUT / "frames.jsonl").write_text("".join(json.dumps(x) + "\n" for x in lines))
    session = {
        "schema_version": 1, "session_id": SESSION_ID, "mode": "arkit", "zone": "room-standin", "note": "stand-in",
        "app_version": "1.0 (1)", "device": {"model": "iPhone16,2", "system_version": "26.1"},
        "started_at_utc": "2026-11-12T06:14:03Z", "ended_at_utc": "2026-11-12T06:14:05Z", "stop_reason": "user",
        "camera_lock": {"wide": {"exposure_duration_s": 0.008333, "iso": 640, "wb_gains": [2.01, 1.0, 1.73],
                                 "wb_temperature_k": 3600, "wb_tint": 0, "lens_position": 0.82,
                                 "geometric_distortion_correction": True}},
        "arkit": {"world_id": "6F1C2A4E-0000-4000-8000-000000000001", "world_alignment": "gravity",
                  "video_format": {"width": W, "height": H, "fps": 30}, "depth_semantic": "sceneDepth",
                  "video_hdr": False,
                  "gating": {"min_translation_m": 0.15, "min_rotation_deg": 7, "min_interval_s": 0.2,
                             "max_speed_m_s": 0.8, "max_angular_deg_s": 45},
                  "image": {"format": "jpeg", "quality": 0.9}},
        "dual_lens": None,
        "counts": {"frames_seen": 60, "frames_kept": 3, "skipped_motion": 50, "skipped_tracking": 7, "dropped_queue": 0},
        "warnings": {"too_fast_s": 0.0, "low_light_s": 0.0, "settings_drift_events": 0, "thermal_max": "nominal"},
    }
    (OUT / "session.json").write_text(json.dumps(session, indent=2) + "\n")
    (OUT / "events.jsonl").write_text(json.dumps({"t": 81234.0, "type": "lock_applied"}) + "\n"
                                      + json.dumps({"t": 81235.4, "type": "stop", "reason": "user"}) + "\n")
    trail = ["t,x,y,z,yaw_deg,tracking"] + [
        f"{81234.5 + 0.1 * j:.1f},{0.075 * j:.3f},{0.0125 * j:.4f},{-0.025 * j:.3f},{2.5 * j:.1f},normal" for j in range(9)]
    (OUT / "trail.csv").write_text("\n".join(trail) + "\n")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
