"""The few helpers that most pipeline scripts share. Standard library only.

Imported as `from common import ...`; `uv run tools/capture/pipeline/<script>.py` puts this folder on sys.path.
"""
import json
import os
import sys
from pathlib import Path

# Training frames have this long edge in pixels (agents/capture-tooling.md §3.1). Never upscaled.
LONG_EDGE = 1920


def die(reason: str) -> None:
    """Exit non-zero with a one-line reason, as every stage promises."""
    print(f"FAILED: {reason}", file=sys.stderr)
    sys.exit(1)


def read_json(path: Path):
    try:
        return json.loads(Path(path).read_text())
    except FileNotFoundError:
        die(f"missing {path}")
    except json.JSONDecodeError as e:
        die(f"{path} is not valid JSON: {e}")


def write_json(path: Path, data) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n")


def write_report(work: Path, stage: str, data: dict) -> Path:
    """Every stage leaves a small summary in W/reports/<stage>.json."""
    path = Path(work) / "reports" / f"{stage}.json"
    write_json(path, data)
    print(f"wrote {path}")
    return path


def training_size(w: int, h: int) -> tuple[int, int]:
    """Size of a training frame: long edge LONG_EDGE (or the original size if smaller)."""
    s = min(1.0, LONG_EDGE / max(w, h))
    return round(w * s), round(h * s)


def check(ok: bool, label: str) -> bool:
    """Print one 'worked if' line."""
    print(f"  [{'ok' if ok else 'CHECK'}] {label}")
    return ok


def gentle_threads() -> int | None:
    """2 when the GENTLE environment variable is non-empty, else None (use every core).

    GENTLE is the repo's one switch for running heavy work while the laptop is in use: the justfile sets it and runs
    the command under `taskpolicy -b` (background priority, efficiency cores). Without just:
    `GENTLE=1 taskpolicy -b uv run tools/capture/pipeline/sfm.py --work W`."""
    if os.environ.get("GENTLE"):
        print("GENTLE is set: 2 threads")
        return 2
    return None
