"""Shared test setup for the capture pipeline.

`uv run --with pytest pytest tools/capture/pipeline/tests` starts pytest in a bare environment (Python 3.14, no numpy, no
pycolmap). The pipeline scripts carry their dependencies inline instead of in a project file, so when they are missing
this file re-runs the same pytest command once under `uv run` with the pipeline's pinned dependencies and Python 3.13
(pycolmap 4.2.1 has no 3.14 wheel).
"""
import os
import sys
from pathlib import Path

import pytest

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

# The ARKit session every test ingests: written by the iOS app's own SessionWriter (CaptureCore FakeARKitSessionTests).
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "fake_arkit_session"

DEPENDENCIES = ["pytest", "numpy", "opencv-python-headless", "pycolmap==4.2.1", "plyfile"]


@pytest.fixture
def arkit_session() -> Path:
    return FIXTURE


def _have_dependencies() -> bool:
    try:
        import cv2, numpy, plyfile, pycolmap  # noqa: F401, E401
    except ImportError:
        return False
    return True


def pytest_configure(config):
    if _have_dependencies() or os.environ.get("CAPTURE_TESTS_REEXEC"):
        return
    # Hand the terminal back from pytest's output capture, then replace this process.
    config.pluginmanager.getplugin("capturemanager").suspend_global_capture(in_=True)
    os.environ["CAPTURE_TESTS_REEXEC"] = "1"
    command = ["uv", "run", "--no-project", "--python", "3.13"]
    for dep in DEPENDENCIES:
        command += ["--with", dep]
    command += ["pytest", *config.invocation_params.args]
    print("pipeline dependencies missing; re-running as: " + " ".join(command), flush=True)
    os.execvp("uv", command)
