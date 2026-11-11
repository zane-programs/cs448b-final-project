"""ingest.py on the ARKit session fixture: the cross-lane contract test (§2.8 item 3)."""
import json
import shutil

import numpy as np
import pytest

import ingest
import poses


def test_ingest_lists_the_clip_and_its_poses(arkit_session, tmp_path):
    ingest.main(["--work", str(tmp_path), str(arkit_session)])
    session = json.loads((arkit_session / "session.json").read_text())
    frames_in = [json.loads(line) for line in (arkit_session / "frames.jsonl").read_text().splitlines() if line]

    clips = json.loads((tmp_path / "clips.json").read_text())["clips"]
    assert [(c["clip"], c["kind"], c["world_id"]) for c in clips] == [
        (session["session_id"], "arkit", session["arkit"]["world_id"])]

    arkit = json.loads((tmp_path / "arkit" / f"{session['session_id']}.json").read_text())
    assert len(arkit["frames"]) == len(frames_in)
    for got, src in zip(arkit["frames"], frames_in):
        assert got["name"].startswith(session["session_id"] + "/") and got["name"].endswith(".jpg")
        assert (arkit_session / got["source"]).exists()
        np.testing.assert_allclose(got["T_world_cam"], src["T_world_cam"])  # poses pass through untouched
        # K follows the image to its training size: projections scale with the image.
        sx = got["size"][0] / src["w"]
        X = poses.apply(poses.matrix_from_row_major(src["T_world_cam"]), [0.1, 0.2, -2.0])
        uv_src = poses.project(src["K"], poses.matrix_from_row_major(src["T_world_cam"]), X)
        uv_got = poses.project(got["K"], poses.matrix_from_row_major(got["T_world_cam"]), X)
        np.testing.assert_allclose(uv_got, uv_src * sx)
        assert max(got["size"]) <= 1920


def test_ingest_rejects_a_frame_whose_image_is_missing(arkit_session, tmp_path):
    broken = tmp_path / "raw" / arkit_session.name
    shutil.copytree(arkit_session, broken)
    first = json.loads((broken / "frames.jsonl").read_text().splitlines()[0])
    (broken / first["image"]).unlink()
    with pytest.raises(SystemExit) as e:
        ingest.main(["--work", str(tmp_path / "work"), str(broken)])
    assert e.value.code == 1
