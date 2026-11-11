#!/usr/bin/env bash
# Mac -> FarmShare: copy a work folder (masked frames only; people are already blacked out) and the pipeline code.
#
#   capture/pipeline/farmshare/upload.sh W <project>       # e.g. upload.sh ~/capture-work/hall/work hall
#
# Sends W/{images,masks,arkit,clips.json,frame.json}, plus W/sparse and W/colmap if they exist, to
# $FS_ROOT/<project>/ through the data transfer node, and capture/pipeline/{*.py,farmshare/} to $FS_ROOT/pipeline/.
# Resumable (rsync --partial): re-run it after a dropped connection. One Duo prompt per 30 min (see env.sh).
set -euo pipefail

if [[ $# -ne 2 ]]; then
  echo "usage: $0 W <project>" >&2
  exit 2
fi
HERE="$(cd "$(dirname "$0")" && pwd)"
# shellcheck source=env.sh
source "$HERE/env.sh"
W="$(cd "$1" && pwd)"
PROJECT="$2"
REMOTE="$FARMSHARE_USER@$FS_DTN"

[[ -d "$W/images" ]] || { echo "FAILED: $W/images missing; run extract_frames.py and mask_people.py first" >&2; exit 1; }
if [[ ! -d "$W/masks" ]]; then echo "warning: no $W/masks; did mask_people.py run? People would be uploaded."; fi

ITEMS=()
for item in images masks arkit clips.json frame.json sparse colmap; do
  if [[ -e "$W/$item" ]]; then ITEMS+=("$W/$item"); fi
done

$FS_SSH "$REMOTE" "mkdir -p '$FS_ROOT/$PROJECT' '$FS_ROOT/pipeline/farmshare'"
echo "upload ${ITEMS[*]} -> $REMOTE:$FS_ROOT/$PROJECT/"
rsync -avP --partial -e "$FS_SSH" "${ITEMS[@]}" "$REMOTE:$FS_ROOT/$PROJECT/"
rsync -avP --partial -e "$FS_SSH" "$HERE"/../*.py "$REMOTE:$FS_ROOT/pipeline/"
rsync -avP --partial -e "$FS_SSH" --exclude FACTS.md "$HERE"/ "$REMOTE:$FS_ROOT/pipeline/farmshare/"
echo "Next, on $FS_LOGIN: cd $FS_ROOT/pipeline/farmshare && PROJECT=$PROJECT bash submit.sh"
