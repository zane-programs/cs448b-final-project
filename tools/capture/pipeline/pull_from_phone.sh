#!/usr/bin/env bash
# Stage 1: copy capture sessions off the iPhone over USB-C with Xcode's devicectl (agents/capture-tooling.md §2.7).
#
#   DEVICE="<iPhone name>" BUNDLE_ID=<bundle id> tools/capture/pipeline/pull_from_phone.sh W [--only <id>]
#
# W is the work folder (<project>/work); sessions land in its sibling <project>/raw/<session_id>/, untouched.
# Sessions already present locally (by name) are skipped. After each copy the file counts are checked against
# session.json. Worked if: every session prints "counts match".
#
# Environment: DEVICE = device name or UDID (`xcrun devicectl list devices`); BUNDLE_ID = the bundle ID the owner set
# in Xcode (the project ships with the placeholder edu.stanford.CHANGEME.afdccapture).
# Manual fallback: Finder -> the iPhone -> Files -> AFDCCapture, drag the session folders into <project>/raw/.
set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "usage: DEVICE=<name|udid> BUNDLE_ID=<bundle id set in Xcode> $0 W [--only <session_id>]" >&2
  exit 2
fi
: "${DEVICE:?set DEVICE to the iPhone name or UDID (xcrun devicectl list devices)}"
: "${BUNDLE_ID:?set BUNDLE_ID to the AFDCCapture bundle ID}"
mkdir -p "$1"
W="$(cd "$1" && pwd)"
RAW="$(dirname "$W")/raw"
ONLY=""
if [[ "${2:-}" == "--only" ]]; then ONLY="${3:?--only needs a session id}"; fi
mkdir -p "$RAW"

# List the sessions. Session ids have a fixed shape (§1.1), so pick them out of devicectl's JSON by pattern rather
# than depending on its JSON layout.
LISTING="$(mktemp)"
trap 'rm -f "$LISTING"' EXIT
xcrun devicectl device info files --device "$DEVICE" --domain-type appDataContainer \
  --domain-identifier "$BUNDLE_ID" --subdirectory Documents/sessions --no-recurse --json-output "$LISTING" >/dev/null
SESSIONS=()
while IFS= read -r id; do SESSIONS+=("$id"); done < <(
  grep -oE '[0-9]{8}T[0-9]{6}Z_[A-Za-z0-9-]+_(arkit|dual_lens)' "$LISTING" | sort -u)
echo "read ${#SESSIONS[@]} session(s) on $DEVICE"

# Number of files a session should contain, from its session.json and frames.jsonl. A frame may have no depth
# ("depth": null), and a lens that recorded nothing is left out of dual_lens.streams.
expected_files() {
  local dir="$1" mode kept
  mode="$(plutil -extract mode raw -o - "$dir/session.json")"
  if [[ "$mode" == arkit ]]; then
    kept="$(plutil -extract counts.frames_kept raw -o - "$dir/session.json")"
    echo "images $kept $(find "$dir/images" -type f | wc -l | tr -d ' ')"
    echo "frames.jsonl $kept $(grep -c . "$dir/frames.jsonl" || true)"
    if [[ -d "$dir/depth" ]]; then
      echo "depth $(grep -cE '"depth" *: *"' "$dir/frames.jsonl" || true) $(find "$dir/depth" -type f | wc -l | tr -d ' ')"
    fi
  else
    echo "videos $(plutil -extract dual_lens.streams raw -o - "$dir/session.json") $(find "$dir" -maxdepth 1 -name 'video_*.mov' | wc -l | tr -d ' ')"
  fi
}

for id in "${SESSIONS[@]}"; do
  if [[ -n "$ONLY" && "$id" != "$ONLY" ]]; then continue; fi
  if [[ -d "$RAW/$id" ]]; then
    echo "skip $id (already in $RAW)"
    continue
  fi
  echo "copy $id -> $RAW/$id"
  xcrun devicectl device copy from --device "$DEVICE" --domain-type appDataContainer \
    --domain-identifier "$BUNDLE_ID" --source "Documents/sessions/$id" --destination "$RAW/$id.partial"
  # Not yet seen on a device: whether the folder's contents or the folder itself lands in --destination.
  if [[ -f "$RAW/$id.partial/$id/session.json" ]]; then
    mv "$RAW/$id.partial/$id" "$RAW/$id"
    rmdir "$RAW/$id.partial"
  else
    mv "$RAW/$id.partial" "$RAW/$id"
  fi
  ok=1
  while read -r what want got; do
    if [[ "$want" != "$got" ]]; then
      echo "  CHECK $what: session.json says $want, copied $got"
      ok=0
    fi
  done < <(expected_files "$RAW/$id")
  if [[ $ok == 1 ]]; then echo "  counts match"; fi
done
echo "Next: uv run tools/capture/pipeline/check_session.py $RAW/<session_id>"
