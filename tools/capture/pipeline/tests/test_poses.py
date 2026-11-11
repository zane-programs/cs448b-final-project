"""poses.py: the §1.4 test vectors (shared with CaptureCore's PoseMath tests) and the conversions built on them."""
import numpy as np
import pytest

import poses

# §1.4 setup: K for a 1920x1080 image, camera centre (1, 1.5, 2), R_wc = I (looking along world -Z).
K = [1000.0, 1000.0, 960.0, 540.0]
T = np.eye(4)
T[:3, 3] = [1.0, 1.5, 2.0]


@pytest.mark.parametrize("point, pixel", [
    ((1.0, 1.5, 0.0), (960.0, 540.0)),
    ((1.2, 1.5, 0.0), (1060.0, 540.0)),
    ((1.0, 1.7, 0.0), (960.0, 440.0)),  # world up appears as image up
])
def test_section_1_4_vectors(point, pixel):
    np.testing.assert_allclose(poses.project(K, T, point), pixel, atol=1e-9)


def test_point_behind_camera_is_rejected():
    assert poses.project(K, T, (1.0, 1.5, 4.0)) is None


def random_pose(rng) -> np.ndarray:
    q, _ = np.linalg.qr(rng.normal(size=(3, 3)))
    q *= np.sign(np.linalg.det(q))
    M = np.eye(4)
    M[:3, :3], M[:3, 3] = q, rng.normal(size=3)
    return M


def test_colmap_conversion_round_trips():
    M = random_pose(np.random.default_rng(1))
    np.testing.assert_allclose(poses.arkit_from_colmap(*poses.colmap_from_arkit(M)), M, atol=1e-12)


def test_colmap_pose_projects_like_arkit_pose():
    """The COLMAP camera looks along +Z: a point projected through (R_cw, t_cw) lands where project() says."""
    rng = np.random.default_rng(2)
    M = random_pose(rng)
    X = poses.apply(M, [0.3, -0.2, -2.0])  # 2 m in front of the ARKit camera
    R_cw, t_cw = poses.colmap_from_arkit(M)
    x = R_cw @ X + t_cw
    assert x[2] > 0
    np.testing.assert_allclose([K[0] * x[0] / x[2] + K[2], K[1] * x[1] / x[2] + K[3]], poses.project(K, M, X))


def test_unproject_depth_inverts_project():
    M = random_pose(np.random.default_rng(3))
    X = poses.apply(M, np.array([[0.4, 0.1, -3.0], [-1.0, -0.5, -1.5]]))
    uv = np.array([poses.project(K, M, x) for x in X])
    depth = np.array([3.0, 1.5])  # distance along the viewing axis
    np.testing.assert_allclose(poses.unproject_depth(K, M, uv[:, 0], uv[:, 1], depth), X, atol=1e-9)


def test_scaling_intrinsics_keeps_projection_consistent():
    X = (1.2, 1.7, 0.0)
    u, v = poses.project(K, T, X)
    np.testing.assert_allclose(poses.project(poses.scale_intrinsics(K, 0.5, 0.5), T, X), (u / 2, v / 2))


def roll(deg: float) -> np.ndarray:
    """Camera rolled about its viewing axis (-Z) by deg; positive = counter-clockwise as the user sees the screen."""
    a = np.radians(deg)
    M = np.eye(4)
    M[:3, :3] = [[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]]
    return M


def test_upright_orientation():
    assert poses.upright_orientation(np.eye(4)) == 1
    assert poses.upright_orientation(roll(180)) == 3
    # Rolled +90: camera +X now points up, so world up is at the image's right edge -> turn CCW to display (8).
    assert poses.upright_orientation(roll(90)) == 8
    assert poses.upright_orientation(roll(-90)) == 6


def test_walk_pose_yaw_convention():
    """architecture.md §4.1: yaw 0 looks along -Z, positive yaw turns left (towards -X)."""
    assert poses.walk_pose([1, 2, 3], [0, 0, -1]) == pytest.approx({"x": 1, "z": 3, "yaw": 0, "pitch": 0})
    assert poses.walk_pose([0, 0, 0], [-1, 0, 0])["yaw"] == pytest.approx(np.pi / 2)
    assert poses.walk_pose([0, 0, 0], [0, 1, -1])["pitch"] == pytest.approx(np.pi / 4)


def test_renderer_frame_puts_origin_on_floor_and_turns_left():
    M = poses.renderer_from_aligned(90.0, [2.0, -1.0], -1.4)
    np.testing.assert_allclose(poses.apply(M, [2.0, -1.4, -1.0]), [0, 0, 0], atol=1e-12)
    # A point 1 m along aligned -Z from the origin ends up along renderer -X after a +90 deg (left) turn.
    np.testing.assert_allclose(poses.apply(M, [2.0, -1.4, -2.0]), [-1, 0, 0], atol=1e-12)
