"""write_scene.py output against the scene.json contract (architecture.md §13.1 SceneManifest, revision 4).

A structural check of the required keys, plus the renderer's own validator (tools/scripts/validate-scene.ts, what
`pnpm validate-scene` runs) when it is on the branch and implemented.
"""
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

import align
import write_scene
from test_align import make_work

REPO = Path(__file__).resolve().parents[4]
VALIDATOR = REPO / "tools" / "scripts" / "validate-scene.ts"


def is_number(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and np.isfinite(x)


def check_pose(pose) -> None:
    assert set(pose) >= {"x", "z", "yaw", "pitch"}
    assert all(is_number(pose[k]) for k in ("x", "z", "yaw", "pitch"))
    assert abs(pose["pitch"]) <= np.radians(60)


def check_polygon(polygon) -> None:
    assert len(polygon) >= 3
    assert all(len(p) == 2 and all(is_number(v) for v in p) for p in polygon)


def point_in_polygon(p, polygon) -> bool:
    """Even-odd rule; independent of how write_scene.py builds or orders the polygon."""
    x, z = p
    hit = False
    for (x1, z1), (x2, z2) in zip(polygon, polygon[1:] + polygon[:1]):
        if (z1 > z) != (z2 > z) and x < x1 + (z - z1) * (x2 - x1) / (z2 - z1):
            hit = not hit
    return hit


@pytest.fixture
def scene_dir(arkit_session, tmp_path):
    work, _ = make_work(arkit_session, tmp_path / "W")
    align.main(["--work", str(work), "--init-frame"])
    (work / "splat").mkdir()
    (work / "splat" / "hall.rad").write_bytes(b"\0" * 1234)  # stand-in bytes; nothing reads the content here
    (work / "reports" / "build_rad.json").write_text(json.dumps(
        {"splats": 5000, "max_sh": 2, "mb_per_million": 20.0, "build_lod": "spark v2.4.0 build-lod --quality --max-sh=2"}))
    out = tmp_path / "public" / "scenes" / "room-test"
    write_scene.main(["--work", str(work), "--id", "room-test", "--out", str(out)])
    return out


def test_scene_json_has_the_required_shape(scene_dir):
    scene = json.loads((scene_dir / "scene.json").read_text())
    assert scene["version"] == 1 and scene["id"] == "room-test"

    (splat,) = scene["splats"]
    assert {"id", "url", "paged"} <= set(splat) <= {"id", "url", "paged", "transform"}
    assert splat["paged"] is True and splat["url"].endswith(".rad")
    assert (scene_dir / splat["url"]).is_file()
    assert "transform" not in splat  # the real scan bakes the frame into the file

    assert scene["splatRender"]["antialiased"] is True
    assert set(scene["splatRender"]["maxSh"]) == {"desktop", "phone"}
    assert all(v in (0, 1, 2, 3) for v in scene["splatRender"]["maxSh"].values())

    for key in ("cutouts", "models", "anchors"):
        assert isinstance(scene[key], list)
    assert scene["views"] and all(isinstance(v["id"], str) for v in scene["views"])
    for view in scene["views"]:
        check_pose(view["pose"])

    nav = scene["nav"]
    assert is_number(nav["eyeHeight"]) and is_number(nav["radius"])
    assert isinstance(nav["obstacles"], list) and nav["walkable"]
    for polygon in nav["walkable"]:
        check_polygon(polygon)
    check_pose(nav["spawn"])
    assert any(point_in_polygon((nav["spawn"]["x"], nav["spawn"]["z"]), poly) for poly in nav["walkable"])
    assert isinstance(scene.get("capture", {}), dict)


@pytest.mark.skipif(not (VALIDATOR.exists() and shutil.which("node")), reason="renderer validator not on this branch")
def test_scene_json_passes_the_renderer_validator(scene_dir):
    """`pnpm validate-scene` runs this same script with the renderer's own parseManifest."""
    result = subprocess.run(["node", str(VALIDATOR), str(scene_dir / "scene.json")], capture_output=True, text=True)
    if "not implemented" in result.stdout + result.stderr:
        pytest.skip("the renderer's parseManifest is not implemented yet")
    assert result.returncode == 0, result.stdout + result.stderr
