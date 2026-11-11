#!/usr/bin/env bash
# Stage 12: make a scene folder written by write_scene.py loadable by the renderer.
#
#   tools/capture/pipeline/publish.sh local room-test       # public/scenes/room-test/ is served by `pnpm dev` as is
#   tools/capture/pipeline/publish.sh r2 arrillaga v3       # upload the binaries to Cloudflare R2 (architecture.md §9.3)
#
# local: checks public/scenes/<id>/ has scene.json and every file it names, runs the renderer's validator
#        (pnpm validate-scene) if it is on this branch, and prints the URL to open.
# r2:    copies public/scenes/<id>/splats/ to r2:$R2_BUCKET/scenes/<id>/<version>/splats/ with rclone. Versions are
#        immutable: an existing version is never overwritten. Then set scene.json's assetBase as printed and commit
#        scene.json (the binaries stay out of git).
#        Needs an rclone remote named "r2" (S3 API token; see README) and R2_BUCKET; R2_PUBLIC_URL for the hint.
# Worked if: ?scene=<id> reaches phase "ready" in the renderer.
set -euo pipefail

if [[ $# -lt 2 ]]; then
  echo "usage: $0 local <scene-id> | $0 r2 <scene-id> <version>" >&2
  exit 2
fi
TARGET="$1"
ID="$2"
REPO="$(cd "$(dirname "$0")/../../.." && pwd)"
SCENE="$REPO/public/scenes/$ID"

[[ -f "$SCENE/scene.json" ]] || { echo "FAILED: $SCENE/scene.json missing; run write_scene.py --out $SCENE" >&2; exit 1; }
while read -r url; do
  [[ -f "$SCENE/$url" ]] || { echo "FAILED: scene.json names $url but $SCENE/$url is missing" >&2; exit 1; }
done < <(grep -oE '"url": *"[^"]+"' "$SCENE/scene.json" | sed -E 's/.*"([^"]+)"$/\1/')
echo "read $SCENE/scene.json; every file it names is present"
if [[ -f "$REPO/tools/scripts/validate-scene.ts" ]]; then
  (cd "$REPO" && pnpm validate-scene "$SCENE/scene.json")
else
  echo "(tools/scripts/validate-scene.ts not on this branch; skipped pnpm validate-scene)"
fi

case "$TARGET" in
  local)
    echo "Worked if: pnpm dev, then open http://localhost:5173/?scene=$ID&debug=1 and it reaches phase \"ready\"."
    ;;
  r2)
    VERSION="${3:?r2 needs a version, e.g. v3}"
    : "${R2_BUCKET:?set R2_BUCKET to the bucket name}"
    DEST="r2:$R2_BUCKET/scenes/$ID/$VERSION"
    if [[ -n "$(rclone lsf "$DEST/" 2>/dev/null || true)" ]]; then
      echo "FAILED: $DEST already exists; versions are immutable, pick a new one" >&2
      exit 1
    fi
    rclone copy --progress "$SCENE/splats" "$DEST/splats"
    rclone lsl "$DEST/"
    echo "wrote $DEST/splats/"
    echo "Now set \"assetBase\": \"${R2_PUBLIC_URL:-https://<bucket public URL>}/scenes/$ID/$VERSION/\" in"
    echo "$SCENE/scene.json and commit it. Worked if: ?scene=$ID reaches phase \"ready\" on the deployed site."
    ;;
  *)
    echo "unknown target $TARGET (local | r2)" >&2
    exit 2
    ;;
esac
