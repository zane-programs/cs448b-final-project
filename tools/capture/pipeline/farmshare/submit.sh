#!/usr/bin/env bash
# On FarmShare (rice): structure from motion, then training once it succeeds.
#
#   cd /farmshare/user_data/$USER/capture/pipeline/farmshare
#   PROJECT=hall bash submit.sh                 # sfm.sbatch, then train.sbatch after it
#   PROJECT=hall SKIP_SFM=1 bash submit.sh      # W/sparse/0 was uploaded from the Mac: train only
#   PROJECT=hall STEPS=30000 CAP=3000000 bash submit.sh
#
# Watch with `squeue -u $USER`; logs are capture-sfm-<job>.out and capture-train-<job>.out in this folder.
set -euo pipefail
: "${PROJECT:?set PROJECT=<project>, the folder name used with upload.sh}"
cd "$(dirname "$0")"

if [[ "${SKIP_SFM:-0}" == 1 ]]; then
  train_job="$(sbatch --parsable --export=ALL,PROJECT="$PROJECT" train.sbatch)"
else
  sfm_job="$(sbatch --parsable --export=ALL,PROJECT="$PROJECT" sfm.sbatch)"
  echo "submitted sfm job $sfm_job"
  train_job="$(sbatch --parsable --dependency=afterok:"$sfm_job" --export=ALL,PROJECT="$PROJECT" train.sbatch)"
fi
echo "submitted train job $train_job"
echo "When it finishes, on the Mac: tools/capture/pipeline/farmshare/download.sh W $PROJECT $train_job"
