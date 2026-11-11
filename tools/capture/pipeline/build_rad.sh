#!/usr/bin/env bash
# Stage 10: W/splat/clean.ply -> W/splat/hall.rad (Spark's paged LoD format, architecture.md §14.1).
#
#   tools/capture/pipeline/build_rad.sh W [--max-sh N] [--cluster-sh]
#
# Uses the renderer's tools/scripts/build-rad.sh when it exists (it builds Spark v2.4.0's build-lod itself; SPARK_SRC
# points it at a Spark checkout); otherwise a build-lod binary directly. Either way:
#   build-lod --quality --max-sh=N [--cluster-sh] clean.ply      (it writes clean-lod.rad next to its input)
# --cluster-sh is off by default: on a real scan it saved almost nothing and took far longer.
# Environment: BUILD_LOD = path to build-lod for the fallback (default: build-lod on PATH). To build it: in Spark
# v2.4.0's rust/build-lod, `cargo build --release` (about 76 s on the M1 Pro).
# Worked if: the printed size keeps the scene's .rad files within 150 MB in total (architecture.md §14.1); MB per
# million splats answers the renderer's remaining question on SH degree.
set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "usage: $0 W [--max-sh N] [--cluster-sh]" >&2
  exit 2
fi
W="$(cd "$1" && pwd)"
shift
MAX_SH=2
CLUSTER_SH=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --max-sh) MAX_SH="$2"; shift 2 ;;
    --cluster-sh) CLUSTER_SH="--cluster-sh"; shift ;;
    *) echo "unknown option $1" >&2; exit 2 ;;
  esac
done

IN="$W/splat/clean.ply"
OUT="$W/splat/hall.rad"
REPO="$(cd "$(dirname "$0")/../../.." && pwd)"
[[ -f "$IN" ]] || { echo "FAILED: $IN missing; run cleanup.py first" >&2; exit 1; }
rm -f "$OUT"

rm -f "$W/splat/clean-lod.rad"
# Both routes run `build-lod --quality --max-sh=N`, which writes clean-lod.rad next to clean.ply.
if [[ -x "$REPO/tools/scripts/build-rad.sh" ]]; then
  TOOL="tools/scripts/build-rad.sh (spark v2.4.0 build-lod --quality --max-sh=$MAX_SH $CLUSTER_SH)"
  echo "running: $REPO/tools/scripts/build-rad.sh $IN --max-sh=$MAX_SH $CLUSTER_SH"
  "$REPO/tools/scripts/build-rad.sh" "$IN" "--max-sh=$MAX_SH" ${CLUSTER_SH:+"$CLUSTER_SH"}
else
  BUILD_LOD="${BUILD_LOD:-$(command -v build-lod || true)}"
  [[ -x "$BUILD_LOD" ]] || { echo "FAILED: no tools/scripts/build-rad.sh and no build-lod (set BUILD_LOD)" >&2; exit 1; }
  TOOL="spark v2.4.0 build-lod --quality --max-sh=$MAX_SH $CLUSTER_SH"
  echo "running: $BUILD_LOD --quality --max-sh=$MAX_SH $CLUSTER_SH $IN"
  "$BUILD_LOD" --quality "--max-sh=$MAX_SH" ${CLUSTER_SH:+"$CLUSTER_SH"} "$IN"
fi
[[ -f "$W/splat/clean-lod.rad" ]] || { echo "FAILED: build-lod wrote no $W/splat/clean-lod.rad" >&2; exit 1; }
mv "$W/splat/clean-lod.rad" "$OUT"

BYTES="$(stat -f %z "$OUT" 2>/dev/null || stat -c %s "$OUT")"
SPLATS="$(LC_ALL=C grep -a -m1 '^element vertex' "$IN" | awk '{print $3}')"
MB="$(awk -v b="$BYTES" 'BEGIN { printf "%.2f", b / 1e6 }')"
MB_PER_M="$(awk -v b="$BYTES" -v n="$SPLATS" 'BEGIN { printf "%.2f", (b / 1e6) / (n / 1e6) }')"
mkdir -p "$W/reports"
printf '{\n  "rad": "%s",\n  "bytes": %s,\n  "splats": %s,\n  "mb": %s,\n  "mb_per_million": %s,\n  "max_sh": %s,\n  "cluster_sh": %s,\n  "build_lod": "%s"\n}\n' \
  "$OUT" "$BYTES" "$SPLATS" "$MB" "$MB_PER_M" "$MAX_SH" "$([[ -n "$CLUSTER_SH" ]] && echo true || echo false)" \
  "${TOOL% }" > "$W/reports/build_rad.json"

echo "wrote $OUT: $MB MB, $SPLATS splats (input), $MB_PER_M MB per million; and $W/reports/build_rad.json"
echo "Worked if: $MB MB keeps the scene within its 150 MB .rad budget (architecture.md §14.1)."
