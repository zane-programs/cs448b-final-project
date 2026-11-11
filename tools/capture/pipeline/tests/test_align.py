"""align.py on a synthetic SfM model: the fixture's ARKit poses moved into an arbitrary frame by a known Sim(3).

align.py must undo that Sim(3), find the floor, and apply frame.json's yaw and origin, all to 1e-6.
"""
import json

import numpy as np
import pycolmap
import pytest

import align
import ingest
import poses

# ARKit world -> "SfM" frame: what an SfM run with arbitrary scale, rotation and origin would produce.
AXIS_ANGLE = np.array([0.3, -1.1, 0.4])
SFM_FROM_ARKIT = poses.sim3_matrix(0.37, pycolmap.Rotation3d(AXIS_ANGLE).matrix(), [4.0, -2.0, 7.5])
FLOOR_Y = -1.4  # the synthetic floor's height in the ARKit world (the app fixture's floor is there too)


def make_sfm_model(work, frames) -> None:
    rec = pycolmap.Reconstruction()
    camera = pycolmap.Camera.create_from_model_name(1, "PINHOLE", 500.0, 640, 360)
    rec.add_camera_with_trivial_rig(camera)
    for image_id, f in enumerate(frames, start=1):
        T = poses.matrix_from_row_major(f["T_world_cam"])
        T_sfm = np.eye(4)  # same camera, expressed in the SfM frame (rotation turned, centre moved and scaled)
        T_sfm[:3, :3] = SFM_FROM_ARKIT[:3, :3] / 0.37 @ T[:3, :3]
        T_sfm[:3, 3] = poses.apply(SFM_FROM_ARKIT, T[:3, 3])
        R_cw, t_cw = poses.colmap_from_arkit(T_sfm)
        image = pycolmap.Image(name=f["name"], camera_id=1, image_id=image_id)
        rec.add_image_with_trivial_frame(image, pycolmap.Rigid3d(np.hstack([R_cw, t_cw[:, None]])))
    rng = np.random.default_rng(0)
    floor = np.column_stack([rng.uniform(-2, 2, 200), np.full(200, FLOOR_Y), rng.uniform(-4, 0, 200)])
    wall = np.column_stack([rng.uniform(-2, 2, 50), rng.uniform(0.0, 1.5, 50), np.full(50, -3.0)])
    for p in poses.apply(SFM_FROM_ARKIT, np.vstack([floor, wall])):
        rec.add_point3D(p, pycolmap.Track())
    out = work / "colmap" / "sparse" / "0"
    out.mkdir(parents=True)
    rec.write(out)


@pytest.fixture
def work(arkit_session, tmp_path):
    return make_work(arkit_session, tmp_path)


def make_work(arkit_session, tmp_path):
    """W after ingest.py and a (synthetic) sfm.py: returns (W, posed frames)."""
    ingest.main(["--work", str(tmp_path), str(arkit_session)])
    clip = json.loads((tmp_path / "clips.json").read_text())["clips"][0]["clip"]
    arkit_path = tmp_path / "arkit" / f"{clip}.json"
    arkit = json.loads(arkit_path.read_text())
    # pycolmap's robust Sim(3) returns None when given exactly 3 point pairs (its minimal sample), and the
    # contract fixture has 3 frames. So add a second pass over the same poses, 1 m higher and turned 90 deg, as
    # if the clip went on: real clips have hundreds of frames.
    lift = poses.yaw_matrix(90.0)
    lift[1, 3] = 1.0
    extra = [{**f, "name": f["name"].replace(".jpg", "_b.jpg"),
              "T_world_cam": (lift @ poses.matrix_from_row_major(f["T_world_cam"])).reshape(-1).tolist()}
             for f in arkit["frames"]]
    arkit["frames"] += extra
    arkit_path.write_text(json.dumps(arkit))
    make_sfm_model(tmp_path, arkit["frames"])
    return tmp_path, arkit["frames"]


def test_align_recovers_the_known_transform(work):
    work, frames = work
    a, b = frames[0], frames[-1]
    tape = float(np.linalg.norm(poses.matrix_from_row_major(a["T_world_cam"])[:3, 3]
                                - poses.matrix_from_row_major(b["T_world_cam"])[:3, 3]))
    frame = {"yaw_deg": 30.0, "origin_xz": [0.5, -1.0], "floor_y": "auto",
             "crop_box": {"min": [-10, -0.02, -10], "max": [10, 4, 10]},
             "checks": [{"label": "first to last camera", "a_image": a["name"], "b_image": b["name"], "metres": tape}]}
    (work / "frame.json").write_text(json.dumps(frame))

    align.main(["--work", str(work)])
    report = json.loads((work / "reports" / "align.json").read_text())

    (world,) = report["worlds"].values()
    np.testing.assert_allclose(world["sfm_to_world"], np.linalg.inv(SFM_FROM_ARKIT), atol=1e-6)
    assert world["inlier_ratio"] == 1.0
    assert report["floor_y_used"] == pytest.approx(FLOOR_Y, abs=1e-6)
    assert report["checks"][0]["error_pct"] == pytest.approx(0, abs=1e-4)

    # Every aligned camera equals its ARKit pose carried into the renderer frame by frame.json alone.
    expected = poses.renderer_from_aligned(30.0, [0.5, -1.0], FLOOR_Y)
    rec = pycolmap.Reconstruction(work / "sparse" / "0")
    for f in frames:
        image = rec.find_image_with_name(f["name"])
        pose = image.cam_from_world()
        got = poses.arkit_from_colmap(pose.rotation.matrix(), np.asarray(pose.translation))
        np.testing.assert_allclose(got, expected @ poses.matrix_from_row_major(f["T_world_cam"]), atol=1e-6)


def test_init_frame_writes_a_starter_frame(work):
    work, frames = work
    align.main(["--work", str(work), "--init-frame"])
    frame = json.loads((work / "frame.json").read_text())
    centres = np.array([poses.matrix_from_row_major(f["T_world_cam"])[:3, 3] for f in frames])
    assert frame["yaw_deg"] == 0 and frame["floor_y"] == "auto"
    np.testing.assert_allclose(frame["origin_xz"], centres[:, [0, 2]].mean(axis=0), atol=1e-3)
    # Cameras sit inside the crop box (renderer frame: floor at y = 0, so cameras are ~1.4 m up).
    assert frame["crop_box"]["min"][1] < 1.4 < frame["crop_box"]["max"][1]
    with pytest.raises(SystemExit):  # a second --init-frame must not overwrite the owner's edits
        align.main(["--work", str(work), "--init-frame"])
