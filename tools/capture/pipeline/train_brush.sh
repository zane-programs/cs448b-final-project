#!/usr/bin/env bash
# Stage 8 (Mac): train a splat with Brush on the aligned dataset in W.
#
#   tools/capture/pipeline/train_brush.sh W [iters=30000] [max_splats=1500000]
#   GENTLE=1 MAX_RES=800 taskpolicy -b tools/capture/pipeline/train_brush.sh W 2000 200000   # small run, laptop in use
#
# In:  W/images, W/masks (optional), W/sparse/0 (aligned by align.py: renderer frame, metres).
# Out: W/splat/master.ply, W/train/brush/ (exports, eval images), W/train/brush.log, W/reports/train.json.
# Worked if: the eval PSNR in the log is above ~22 dB on the test room, and master.ply opens in SuperSplat with the
# floor at y = 0.
#
# Environment:
#   BRUSH    brush-cli binary (default ~/.cargo/bin/brush-cli, installed per agents/capture-tooling.md §3.2)
#   MAX_RES  longest image side Brush trains at (default 1920)
#   GENTLE   non-empty (the justfile's default): a 2 GiB frame cache instead of 6 GiB. Run under `taskpolicy -b` for
#            background CPU priority. The GPU cannot be throttled, so keep a gentle run small (iters, MAX_RES, splats).
set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "usage: $0 W [iters=30000] [max_splats=1500000]" >&2
  exit 2
fi
W="$(cd "$1" && pwd)"
ITERS="${2:-30000}"
MAX_SPLATS="${3:-1500000}"
MAX_RES="${MAX_RES:-1920}"
BRUSH="${BRUSH:-$HOME/.cargo/bin/brush-cli}"
BRUSH_COMMIT=1388f74

[[ -x "$BRUSH" ]] || { echo "FAILED: $BRUSH not found; install Brush (agents/capture-tooling.md §3.2)" >&2; exit 1; }
[[ -f "$W/sparse/0/images.bin" ]] || { echo "FAILED: $W/sparse/0 missing; run align.py first" >&2; exit 1; }

# Brush loads every COLMAP model and .ply it finds under the folder it is given: it would pick the unaligned
# W/colmap/sparse/0 (same image count; ties go to the alphabetically first path) and start from the newest .ply in
# W/splat/. So it gets a folder holding only links to the aligned dataset.
STAGE="$W/train/brush_input"
rm -rf "$STAGE"
mkdir -p "$STAGE/sparse" "$W/splat"
ln -s "$W/images" "$STAGE/images"
ln -s "$W/sparse/0" "$STAGE/sparse/0"
if [[ -d "$W/masks" ]]; then ln -s "$W/masks" "$STAGE/masks"; fi

OUT="$W/train/brush"
rm -rf "$OUT"
cmd=("$BRUSH" "$STAGE"
  --total-train-iters "$ITERS" --max-splats "$MAX_SPLATS" --sh-degree 2
  --render-mode mip                # anti-aliased training, matching the renderer's splatRender.antialiased: true
  --max-resolution "$MAX_RES" --eval-split-every 30 --eval-save-to-disk
  --export-path "$OUT"             # absolute: a relative path would be taken from the dataset's parent folder
  --export-name 'splat_{iter}.ply' --export-every "$ITERS")
if [[ -n "${GENTLE:-}" ]]; then
  cmd+=(--max-scene-batch-cache-size 2GiB)
fi

echo "read $STAGE -> images, masks, sparse/0 of $W"
echo "running: ${cmd[*]}"
# brush-cli logs "Eval iter N: PSNR x, ssim y" and "Refine iter N, M splats." only at info level.
RUST_LOG="${RUST_LOG:-info}" "${cmd[@]}" 2>&1 | tee "$W/train/brush.log"

PLY="$OUT/splat_${ITERS}.ply"
[[ -f "$PLY" ]] || { echo "FAILED: Brush did not write $PLY (see $W/train/brush.log)" >&2; exit 1; }
cp "$PLY" "$W/splat/master.ply"
SPLATS="$(LC_ALL=C grep -a -m1 '^element vertex' "$PLY" | awk '{print $3}')"
PSNR="$(LC_ALL=C grep -ao 'Eval iter [0-9]*: PSNR [0-9.]*' "$W/train/brush.log" | tail -1 | awk '{print $NF}' || true)"
mkdir -p "$W/reports"
printf '{\n  "trainer": "brush@%s",\n  "iters": %s,\n  "max_splats": %s,\n  "max_resolution": %s,\n  "splats": %s,\n  "eval_psnr": %s\n}\n' \
  "$BRUSH_COMMIT" "$ITERS" "$MAX_SPLATS" "$MAX_RES" "$SPLATS" "${PSNR:-null}" > "$W/reports/train.json"

echo "wrote $W/splat/master.ply ($SPLATS splats) and $W/reports/train.json"
echo "Worked if: eval PSNR ${PSNR:-(not found in the log)} dB is above ~22 on the test room, and master.ply opens in"
echo "SuperSplat with the floor at y = 0."
