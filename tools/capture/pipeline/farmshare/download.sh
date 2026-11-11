#!/usr/bin/env bash
# FarmShare -> Mac: bring back one training job's results, and the reports written on the cluster.
#
#   tools/capture/pipeline/farmshare/download.sh W <project> <train job id>
#
# Copies $FS_ROOT/<project>/train/<job>/{ply,renders,stats} to W/train/<job>/, $FS_ROOT/<project>/reports/ to
# W/reports/, and $FS_ROOT/<project>/sparse/ to W/sparse/ (align.py's output, which write_scene.py needs), then
# copies the last PLY to W/splat/master.ply. Worked if: master.ply exists and W/train/<job>/renders looks right.
set -euo pipefail

if [[ $# -ne 3 ]]; then
  echo "usage: $0 W <project> <train job id>" >&2
  exit 2
fi
HERE="$(cd "$(dirname "$0")" && pwd)"
# shellcheck source=env.sh
source "$HERE/env.sh"
W="$(cd "$1" && pwd)"
PROJECT="$2"
JOB="$3"
SRC="$FARMSHARE_USER@$FS_DTN:$FS_ROOT/$PROJECT"

mkdir -p "$W/train/$JOB" "$W/reports" "$W/splat"
for sub in ply renders stats; do
  rsync -avP --partial -e "$FS_SSH" "$SRC/train/$JOB/$sub" "$W/train/$JOB/"
done
rsync -avP --partial -e "$FS_SSH" "$SRC/reports/" "$W/reports/"
rsync -avP --partial -e "$FS_SSH" "$SRC/sparse" "$W/"

# gsplat names exports point_cloud_<step>.ply with 0-based steps; take the highest.
STEP="$(find "$W/train/$JOB/ply" -name 'point_cloud_*.ply' | sed -E 's/.*point_cloud_([0-9]+)\.ply$/\1/' | sort -n | tail -1)"
[[ -n "$STEP" ]] || { echo "FAILED: no point_cloud_*.ply in $W/train/$JOB/ply" >&2; exit 1; }
LAST="$W/train/$JOB/ply/point_cloud_$STEP.ply"
cp "$LAST" "$W/splat/master.ply"
printf '{\n  "trainer": "gsplat@512d366",\n  "job": "%s",\n  "ply": "%s"\n}\n' "$JOB" "$LAST" > "$W/reports/train.json"
echo "wrote $W/splat/master.ply (from $LAST) and $W/reports/train.json"
echo "Next: uv run tools/capture/pipeline/cleanup.py --work $W"
