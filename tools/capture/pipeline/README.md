# Capture pipeline

Turns phone captures (AFDCCapture sessions, or a Gaussian SplatKing export) into a Gaussian splat the renderer
loads: `.rad` plus a starter `scene.json`. Spec: `agents/capture-tooling.md` §1 (session format, coordinate
conventions) and §3–§5.

One script per stage. Every Python script is a standalone `uv run` script with its dependencies inline, prints what
it read and wrote, ends with "Worked if:" lines (`[ok]` or `CHECK`), exits non-zero with a one-line reason on
failure, and leaves a summary in `W/reports/<stage>.json`. All coordinate conversions are in `poses.py`.

## Folders

```
~/capture-work/<project>/
  raw/<session_id>/      untouched phone copies (pull_from_phone.sh writes here); raw/splatking/<name>.zip
  work/                  = W, the --work folder of every stage; outside git, may contain people until stage 5
    clips.json  arkit/<clip>.json  images/<clip>/*.jpg  masks/<clip>/*.jpg.png  colmap/  sparse/0/
    frame.json  train/  splat/{master,clean}.ply  splat/hall.rad  reports/
```

`W` is a standard COLMAP dataset after stage 7 (`images/`, `masks/`, `sparse/0`): Brush and gsplat read it directly.

## Stages

`just` is optional: every shortcut below wraps one ordinary command, shown beside it, run from the repo root. With
`just`, heavy stages run at background priority on macOS and with `GENTLE=1` (see "Running gently" below);
`just fast=1 <recipe>` runs them at full speed.

| # | Shortcut | Runs | In → out | Worked if |
|---|---|---|---|---|
| 1 | `just capture-pull W` | `DEVICE=… BUNDLE_ID=… tools/capture/pipeline/pull_from_phone.sh W [--only ID]` | iPhone over USB-C → `raw/<id>/` | "counts match" per session |
| 2a | `just capture-check SESSION` | `uv run tools/capture/pipeline/check_session.py raw/<id> [--work W]` | `raw/<id>` → printed report | exposure/ISO spread < 5%, lens position constant |
| 2b | `just capture-inspect SESSION` | `uv run tools/capture/pipeline/inspect_session.py raw/<id> [--work W]` | `raw/<id>` → LiDAR `<id>_points.ply` | walls flat and single in a PLY viewer |
| 3 | `just capture-ingest W raw/A raw/B …` | `uv run tools/capture/pipeline/ingest.py --work W raw/A raw/B …` | sessions, SplatKing zips, image folders → `clips.json`, `arkit/*.json` | every clip listed with the right kind |
| 4 | `just capture-frames W` | `uv run tools/capture/pipeline/extract_frames.py --work W` | clips → `images/<clip>/*.jpg` (1920 px) | dropped share < 30% per photo clip |
| 5 | `just capture-masks W [--strict]` | `uv run tools/capture/pipeline/mask_people.py --work W [--strict] [--force]` | `images/` → `masks/`, people blacked out, `reports/mask_review/NNN.jpg` | every frame on the sheets shows its people tinted red |
| 5r | `just capture-masks W --drop NAME …` then `just capture-masks W --reviewed` | `uv run tools/capture/pipeline/mask_people.py --work W --drop NAME …` / `--reviewed` | frames with a missed person removed; `reports/mask_review_ok.json` | `--check-reviewed` prints `ok` (upload refuses otherwise) |
| 6 | `just capture-sfm W` | `uv run tools/capture/pipeline/sfm.py --work W [--mapper incremental] [--gpu]` | `images/`, `masks/` → `colmap/sparse/0` | ≥ 95% registered per clip, reprojection < 1.5 px, 1 model |
| 7 | `just capture-align W [--init-frame]` | `uv run tools/capture/pipeline/align.py --work W [--init-frame] [--arkit-only CLIP]` | SfM model, `arkit/`, `frame.json` → `sparse/0` (renderer frame) | Sim(3) inliers ≥ 80%, scale spread < 2%, floor RMS < 2 cm, tape within 2% |
| 8 | `just capture-train W [iters] [splats]` | `tools/capture/pipeline/train_brush.sh W [iters=30000] [max_splats=1500000]` | `images/`, `masks/`, `sparse/0` → `splat/master.ply` | eval PSNR > ~22 dB; floor at y ≈ 0 in SuperSplat |
| 9 | `just capture-cleanup W` | `uv run tools/capture/pipeline/cleanup.py --work W [--force]` | `master.ply`, `frame.json` → `splat/clean.ply` | removed counts plausible; then SuperSplat by hand |
| 10 | `just capture-rad W` | `tools/capture/pipeline/build_rad.sh W [--max-sh N] [--cluster-sh]` | `clean.ply` → `splat/hall.rad` | the scene's `.rad` files total ≤ 150 MB |
| 11 | `just capture-scene W ID` | `uv run tools/capture/pipeline/write_scene.py --work W --id ID --out public/scenes/ID/` | `hall.rad`, aligned cameras, reports → `scene.json`, `splats/hall.rad` | `pnpm validate-scene public/scenes/ID/scene.json` |
| 12 | `just capture-publish local ID` | `tools/capture/pipeline/publish.sh local ID` (or `r2 ID vN`) | the scene folder → local check, or R2 upload | `?scene=ID` reaches `ready` |
| – | `just capture-test` | `uv run --with pytest pytest tools/capture/pipeline/tests` | | all pass |

## Run the test clip (§5.1, run 1: ARKit clip A alone)

```sh
P=~/capture-work/room; W=$P/work
DEVICE="<iPhone name>" BUNDLE_ID=<bundle id> just capture-pull $W
just capture-check $P/raw/<id> && just capture-inspect $P/raw/<id>
just capture-ingest $W $P/raw/<id>
just capture-frames $W
just capture-masks $W --strict          # people were around: strict. Then look at every $W/reports/mask_review/*.jpg
just capture-masks $W --drop <clip>/<name>.jpg ...   # only if a sheet shows a person not tinted red
just capture-masks $W --reviewed        # after looking at every sheet; uploads refuse until this is done
just capture-sfm $W
just capture-align $W --init-frame      # then edit $W/frame.json (yaw, origin, crop box, tape check), and:
just capture-align $W
just fast=1 capture-train $W            # full-size training: when the Mac is free (or use FarmShare)
just capture-cleanup $W                 # then SuperSplat: remove floaters and people, export over clean.ply
just capture-rad $W && just capture-scene $W room-test
just capture-publish local room-test    # then pnpm dev and open ?scene=room-test&debug=1
```

Without `just`, each line is the "Runs" column of the table above. For A+B (run 2) pass both session folders to the
ingest step; for C (run 3) pass `raw/splatking/<name>.zip`.

## People: masking and the review before any upload

FarmShare is not approved for personal information, so people are masked and blacked out on the Mac, and a person
checks every frame, before anything leaves the laptop. Order: mask → look at the sheets → drop frames or redo the
clip with `--strict` → `--reviewed` → upload.

- **Gated (default)** masks a frame only where Vision also finds a body box or a face, because the mask requests on
  their own hallucinate people on pipes and blank walls (5 of 14 frames of the ETH3D "pipes" test set; 0 when gated).
  A person both detectors miss (far away, back turned, half hidden, cut by the frame edge, blurred) gets no mask.
- **`--strict`** sends every frame to the mask requests. Use it for any clip shot while people were around: a lost
  patch of blank wall costs little. To redo a clip that was masked gated: `extract_frames.py --work W --only CLIP`,
  then `mask_people.py --work W --strict`.
- **Review sheets** `W/reports/mask_review/NNN.jpg`: every frame in capture order, upright, 80 to a sheet, masked area
  tinted red, name under each. A few hundred frames take minutes to skim.
- **`--drop NAME …`** deletes frames that show a missed person (listed in `reports/masks.json`); re-run `sfm.py` after.
- **`--reviewed`** records the review (date and frame count in `reports/mask_review_ok.json`). It goes stale when any
  image or mask changes or the frame count does; `farmshare/upload.sh` runs `--check-reviewed` and refuses until
  every frame has a mask and the review is current. `publish.sh` has no such check (it ships a trained splat, not
  frames), but the same review comes before any upload of frames anywhere.

What it can promise: every frame went through Vision and was seen by a person before upload. What it cannot: that
Vision found every person, or that the reviewer spotted every miss. Any miss also trains that person into the
splat; the SuperSplat cleanup pass is the last place to remove them.

## Running gently on the laptop

Structure from motion and training otherwise take every core (and the GPU). The repo has one switch for this, the
`GENTLE` environment variable, which the `just` recipes set by default along with `taskpolicy -b` (background priority:
the efficiency cores only):

- `sfm.py` and `extract_frames.py` use 2 threads when `GENTLE` is non-empty.
- `train_brush.sh` uses a 2 GiB frame cache instead of 6 GiB. macOS cannot throttle the GPU, so a gentle training
  run must also be small: `GENTLE=1 MAX_RES=800 taskpolicy -b tools/capture/pipeline/train_brush.sh W 2000 200000`.
  Run full-size training when the machine is free (`just fast=1 capture-train W`), or on FarmShare.
- Without `just`: `GENTLE=1 taskpolicy -b uv run tools/capture/pipeline/sfm.py --work W`.
- Gentle is much slower: on the M1 Pro, SIFT on 14 frames of 1920 px took about 20 minutes gently (about 90 s a
  frame). For the test room's few hundred frames, run `just fast=1 capture-sfm W` when the machine is free.

## FarmShare (hall-scale training)

The owner runs these; they need a password and Duo. Set `FARMSHARE_USER` in `farmshare/env.sh` first.

1. On rice: `bash first_login_check.sh` (copy it there, or after the first upload it is in
   `/farmshare/user_data/$USER/capture/pipeline/farmshare/`); paste the output into `farmshare/FACTS.md`.
2. On rice: `srun -p gpu --gres=gpu:1 --time=1:00:00 --pty bash`, then `bash setup_env.sh` (set `CUDA_MODULE` and
   `TORCH_CUDA_ARCH_LIST` from the facts). The last line must print the GPU name and `True`.
3. On the Mac, after stages 3–5 and the mask review (`--reviewed`; the upload refuses without it):
   `just farmshare-upload $W hall` (runs `tools/capture/pipeline/farmshare/upload.sh $W hall`).
4. On rice: `cd /farmshare/user_data/$USER/capture/pipeline/farmshare && PROJECT=hall bash submit.sh`
   (`SKIP_SFM=1` if `sparse/0` was made on the Mac; `STEPS`, `CAP` to change training length and splat cap).
5. On the Mac: `just farmshare-download $W hall <train job id>` (runs
   `tools/capture/pipeline/farmshare/download.sh $W hall <job>`), then stages 9–12.

## What the owner does by hand

1. Set the app's bundle ID and signing team in Xcode; run it on the phone.
2. The §2.8 on-device checklist.
3. Shoot the §5.1 test room (A, B, C) and tape-measure one wall-to-wall distance.
4. Edit `W/frame.json` after the first `align.py --init-frame`: `yaw_deg` (+X along the serving line),
   `origin_xz`, `crop_box`, and a `checks` entry naming two images whose camera centres are the taped distance apart.
5. FarmShare: `FARMSHARE_USER` in `env.sh`, `first_login_check.sh` → `FACTS.md`, `setup_env.sh`.
6. SuperSplat cleanup passes on `clean.ply`.
7. An R2 S3 API token and an `rclone` remote named `r2` (`wrangler` login is not enough for rclone).
8. Draw the hall's walkable polygons (the convex-hull polygon from `write_scene.py` is a starter only).

## Notes

- **Brush gets a folder of links**, `W/train/brush_input/` → `images`, `masks`, `sparse/0`. Given `W` itself it would
  load every COLMAP model and `.ply` under it: it picks the unaligned `colmap/sparse/0` (same image count, and ties
  go to the alphabetically first path) and initialises from the newest `.ply` in `splat/`.
- **Image names** are `<clip>/<name>.jpg`; masks `<clip>/<name>.jpg.png`, white = keep. COLMAP's `mask_path`, Brush
  and the gsplat patch (`farmshare/gsplat_masks.patch`) all find them by that name.
- **`personmask`** (Apple Vision) is compiled into `tools/` on first use (git-ignored). ARKit frames are shown to
  Vision upright, using gravity from their pose, since the app stores frames in the sensor's landscape orientation.
- **Tests:** `just capture-test`, i.e. `uv run --with pytest pytest tools/capture/pipeline/tests`. They ingest the ARKit
  session named by `FIXTURE` in `tests/conftest.py`: `fake_arkit_session`, written by the iOS app's own encoders.
  `inspect_session.py` on that fixture is a quick cross-check of the pose conventions: every LiDAR point lands on
  the wall plane z = −3 its `note` describes, with the red disc where the note puts it.

## Comparison (§5.1; fill in after the test room)

| Metric | A | A+B | C |
|---|---|---|---|
| Frames used | | | |
| % registered | | | |
| Reprojection error | | | |
| Brush eval PSNR | | | |
| Splats | | | |
| `.rad` MB | | | |
| Tape-distance error | | | |

Plus one screenshot each from the same `views` pose.
