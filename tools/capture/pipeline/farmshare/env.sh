# shellcheck shell=bash
# FarmShare names, sourced by upload.sh and download.sh on the Mac. Edit FARMSHARE_USER once (your SUNet ID).
#
# The owner's known-good conventions (Feb 2026): log in to rice, move data through the DTN, keep data in
# /farmshare/user_data/<user>, keep the venv in home.

FARMSHARE_USER="${FARMSHARE_USER:-}"   # <- your SUNet ID
FS_LOGIN=rice.stanford.edu
FS_DTN=dtn.farmshare.stanford.edu
FS_ROOT="/farmshare/user_data/$FARMSHARE_USER/capture"

# One Duo prompt per session instead of one per ssh/rsync call: later connections reuse the first one for 30 min.
FS_SSH="ssh -o ControlMaster=auto -o ControlPath=$HOME/.ssh/cm-%r@%h:%p -o ControlPersist=30m"

if [[ -z "$FARMSHARE_USER" ]]; then
  echo "set FARMSHARE_USER in tools/capture/pipeline/farmshare/env.sh (or the environment)" >&2
  return 1  # this file is always sourced
fi
export FARMSHARE_USER FS_LOGIN FS_DTN FS_ROOT FS_SSH
