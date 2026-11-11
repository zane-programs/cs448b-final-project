"""Every coordinate conversion in the pipeline lives here and nowhere else (agents/capture-tooling.md §1.4).

Mirrored by tools/capture/ios/CaptureCore/Sources/CaptureCore/PoseMath.swift; both are tested against the §1.4 vectors.

Conventions, in one place:
- ARKit world (worldAlignment = .gravity): right-handed, metres, +Y up.
- ARKit camera: +X along the device's long axis, +Y up, camera looks along -Z. `T_world_cam` maps camera -> world.
- Images are stored unrotated (sensor-native landscape); K = [fx, fy, cx, cy] in pixels, principal point measured
  from the top-left image corner. Pixel +u goes with camera +X, pixel +v with camera -Y.
- COLMAP / OpenCV camera: looks along +Z, +Y down. COLMAP stores world -> camera (R_cw, t_cw).
- Renderer frame (architecture.md §4.1): +Y up, metres, floor at y = 0, +X along the main serving line.
  Pose yaw 0 looks along -Z; positive yaw turns left (counter-clockwise seen from above).

Matrices are 4x4 numpy arrays acting on column vectors: p_new = M @ [x, y, z, 1].
"""
import numpy as np

# Flips camera Y and Z: ARKit camera axes <-> OpenCV camera axes. Its own inverse.
F = np.diag([1.0, -1.0, -1.0])


def matrix_from_row_major(values) -> np.ndarray:
    """frames.jsonl stores T_world_cam as 16 floats, row-major."""
    m = np.asarray(values, dtype=float)
    if m.shape != (16,):
        raise ValueError(f"expected 16 floats, got shape {m.shape}")
    return m.reshape(4, 4)


def colmap_from_arkit(T_world_cam: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """ARKit camera->world pose -> COLMAP world->camera (R_cw, t_cw), OpenCV camera axes."""
    R_wc_cv = T_world_cam[:3, :3] @ F  # columns = OpenCV camera axes expressed in world
    c = T_world_cam[:3, 3]  # camera centre in world
    R_cw = R_wc_cv.T
    return R_cw, -R_cw @ c


def arkit_from_colmap(R_cw: np.ndarray, t_cw: np.ndarray) -> np.ndarray:
    """Inverse of colmap_from_arkit: COLMAP world->camera -> ARKit-convention camera->world 4x4."""
    T = np.eye(4)
    T[:3, :3] = R_cw.T @ F
    T[:3, 3] = -R_cw.T @ t_cw
    return T


def camera_centre_and_forward(R_cw: np.ndarray, t_cw: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Camera centre in world and the unit viewing direction (OpenCV +Z) in world."""
    return -R_cw.T @ t_cw, R_cw[2, :].copy()


def project(K, T_world_cam: np.ndarray, X) -> np.ndarray | None:
    """Pixel (u, v) of world point X seen by an ARKit-posed camera, or None if X is not in front of it."""
    fx, fy, cx, cy = K
    R_cw, t_cw = colmap_from_arkit(T_world_cam)
    x, y, z = R_cw @ np.asarray(X, dtype=float) + t_cw
    if z <= 0:
        return None
    return np.array([fx * x / z + cx, fy * y / z + cy])


def unproject_depth(K, T_world_cam: np.ndarray, u: np.ndarray, v: np.ndarray, depth_m: np.ndarray) -> np.ndarray:
    """World points (N, 3) for pixels (u, v) with depth along the viewing axis, ARKit pose. Inverse of project()."""
    fx, fy, cx, cy = K
    # OpenCV camera coordinates first (+Z forward), then the same pose conversion as project().
    p_cv = np.stack([(u - cx) / fx * depth_m, (v - cy) / fy * depth_m, depth_m], axis=1)
    R_cw, t_cw = colmap_from_arkit(T_world_cam)
    return (p_cv - t_cw) @ R_cw  # = R_cw.T @ (p - t) for each row


def scale_intrinsics(K, sx: float, sy: float) -> list[float]:
    """K for an image resized by (sx, sy). Exact because the principal point is measured from the image corner
    (not from the centre of the first pixel), which is ARKit's and COLMAP's convention."""
    fx, fy, cx, cy = K
    return [fx * sx, fy * sy, cx * sx, cy * sy]


def upright_orientation(T_world_cam: np.ndarray) -> int:
    """EXIF/CGImagePropertyOrientation code that displays this stored (sensor-native) frame with world-up at the top.

    1 = already upright, 3 = upside down, 6 = rotate 90 deg clockwise to display, 8 = rotate 90 deg counter-clockwise.
    Used so that person detection sees people upright when the phone was held in portrait."""
    up_cam = T_world_cam[:3, :3].T @ np.array([0.0, 1.0, 0.0])  # world +Y in ARKit camera axes
    up_u, up_v = up_cam[0], -up_cam[1]  # the same direction in image axes (+u right, +v down)
    if abs(up_v) >= abs(up_u):
        return 1 if up_v < 0 else 3
    # Up points to the image's right edge: the content must turn counter-clockwise to stand upright (code 8).
    return 8 if up_u > 0 else 6


def sim3_matrix(scale: float, R: np.ndarray, t) -> np.ndarray:
    """4x4 for p -> scale * R @ p + t."""
    M = np.eye(4)
    M[:3, :3] = scale * np.asarray(R, dtype=float)
    M[:3, 3] = t
    return M


def apply(M: np.ndarray, points) -> np.ndarray:
    """Apply a 4x4 (rigid or similarity) to points of shape (N, 3) or (3,)."""
    p = np.asarray(points, dtype=float)
    return p @ M[:3, :3].T + M[:3, 3]


def yaw_matrix(yaw_deg: float) -> np.ndarray:
    """Rotation about +Y by yaw_deg (right-handed: positive turns -Z towards -X, i.e. to the left)."""
    a = np.radians(yaw_deg)
    c, s = np.cos(a), np.sin(a)
    M = np.eye(4)
    M[:3, :3] = [[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]]
    return M


def renderer_from_aligned(yaw_deg: float, origin_xz, floor_y: float) -> np.ndarray:
    """frame.json -> 4x4 from the aligned (ARKit reference world) frame to the renderer frame.

    The point (origin_x, floor_y, origin_z) becomes (0, 0, 0); then the scene turns by yaw_deg about +Y. No scale:
    ARKit is already in metres."""
    T = np.eye(4)
    T[:3, 3] = [-origin_xz[0], -floor_y, -origin_xz[1]]
    return yaw_matrix(yaw_deg) @ T


def walk_pose(position, forward) -> dict:
    """Renderer Pose {x, z, yaw, pitch} (radians) for a camera at `position` looking along `forward`."""
    d = np.asarray(forward, dtype=float)
    d = d / np.linalg.norm(d)
    return {
        "x": float(position[0]),
        "z": float(position[2]),
        "yaw": float(np.arctan2(-d[0], -d[2])),  # 0 looks along -Z; looking along -X is +pi/2 (turned left)
        "pitch": float(np.arcsin(np.clip(d[1], -1.0, 1.0))),
    }
