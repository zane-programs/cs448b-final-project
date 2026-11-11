"""The review side of mask_people.py: sheets cover every frame in order, --drop bookkeeping, and the review marker that
farmshare/upload.sh relies on. Tiny synthetic images and hand-made masks; Vision is never run."""
import json
import os
import time

import cv2
import numpy as np
import pytest

import mask_people


def make_work(tmp_path, clips: dict[str, int]):
    """W with images and all-keep masks: {clip: number of frames}."""
    for clip, n in clips.items():
        for i in range(n):
            name = f"{clip}/{i:06d}.jpg"
            (tmp_path / "images" / clip).mkdir(parents=True, exist_ok=True)
            (tmp_path / "masks" / clip).mkdir(parents=True, exist_ok=True)
            cv2.imwrite(str(tmp_path / "images" / name), np.full((24, 32, 3), 100, np.uint8))
            cv2.imwrite(str(tmp_path / "masks" / (name + ".png")), np.full((24, 32), 255, np.uint8))
    return tmp_path


def age_everything(work, seconds=60):
    """Push every image and mask into the past, so a marker written now is newer than all of them."""
    past = time.time() - seconds
    for p in list((work / "images").rglob("*")) + list((work / "masks").rglob("*")):
        os.utime(p, (past, past))


def test_sheets_cover_every_frame_once_in_capture_order():
    names = [f"clipB/{i:06d}.jpg" for i in range(70)] + [f"clipA/{i:06d}.jpg" for i in range(100)]
    pages = mask_people.sheet_pages(list(reversed(names)), per_sheet=80)
    assert [len(p) for p in pages] == [80, 80, 10]
    flat = [n for page in pages for n in page]
    assert flat == sorted(names)  # clipA's frames first, each clip in frame order, nothing repeated or lost


def test_review_sheets_are_written_for_all_frames(tmp_path):
    work = make_work(tmp_path, {"clip": 85})
    sheets = mask_people.write_review_sheets(work)
    assert [p.name for p in sheets] == ["001.jpg", "002.jpg"]


def test_marker_is_fresh_until_a_frame_or_mask_changes(tmp_path):
    work = make_work(tmp_path, {"clip": 3})
    assert not mask_people.review_status(work)[0]  # no marker yet
    age_everything(work)
    mask_people.main(["--work", str(work), "--reviewed"])
    assert mask_people.review_status(work)[0]

    later = time.time() + 5  # a mask rewritten after the review
    os.utime(work / "masks" / "clip" / "000001.jpg.png", (later, later))
    ok, reason = mask_people.review_status(work)
    assert not ok and "--reviewed" in reason


def test_marker_needs_every_frame_masked(tmp_path):
    work = make_work(tmp_path, {"clip": 3})
    (work / "masks" / "clip" / "000002.jpg.png").unlink()
    with pytest.raises(SystemExit):
        mask_people.main(["--work", str(work), "--reviewed"])
    ok, reason = mask_people.review_status(work)
    assert not ok and "no mask" in reason


def test_drop_removes_the_frame_records_it_and_voids_the_review(tmp_path):
    work = make_work(tmp_path, {"clip": 4})
    age_everything(work)
    mask_people.main(["--work", str(work), "--reviewed"])

    mask_people.main(["--work", str(work), "--drop", "clip/000002.jpg"])
    assert not (work / "images" / "clip" / "000002.jpg").exists()
    assert not (work / "masks" / "clip" / "000002.jpg.png").exists()
    report = json.loads((work / "reports" / "masks.json").read_text())
    assert report["dropped_by_hand"] == ["clip/000002.jpg"]
    assert not mask_people.review_status(work)[0]  # 3 frames now, the marker covered 4

    with pytest.raises(SystemExit):  # an unknown name is an error, not a silent no-op
        mask_people.main(["--work", str(work), "--drop", "clip/000099.jpg"])
