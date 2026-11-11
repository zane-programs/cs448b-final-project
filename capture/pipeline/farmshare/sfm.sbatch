#!/bin/bash -l
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --mem=64G
#SBATCH --cpus-per-task=8
#SBATCH --time=48:00:00
#SBATCH --job-name=capture-sfm
#SBATCH --output=capture-sfm-%j.out
# Structure from motion (GPU SIFT and matching) and alignment on an uploaded work folder. Submitted by submit.sh,
# which passes PROJECT. The same sfm.py and align.py as on the Mac, copied by upload.sh.
# Worked if: the log's "Worked if" lines from sfm.py and align.py are all [ok].
set -euo pipefail
if ! type module >/dev/null 2>&1; then source /etc/profile; fi
: "${PROJECT:?submit with PROJECT=<project> (see submit.sh)}"

module load python/3.13.5
module load "${CUDA_MODULE:-cuda}"
# shellcheck source=/dev/null
source "$HOME/venvs/capture/bin/activate"

FS_ROOT="/farmshare/user_data/$USER/capture"
W="$FS_ROOT/$PROJECT"
cd "$FS_ROOT/pipeline"
python sfm.py --work "$W" --gpu
if [[ -f "$W/frame.json" ]]; then
  python align.py --work "$W"
else
  python align.py --work "$W" --init-frame
fi
