#!/bin/bash -l
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --mem=64G
#SBATCH --cpus-per-task=8
#SBATCH --time=48:00:00
#SBATCH --job-name=capture-train
#SBATCH --output=capture-train-%j.out
# gsplat MCMC training on an aligned work folder (W/images, W/masks, W/sparse/0). Submitted by submit.sh, which
# passes PROJECT, and optionally STEPS (default 30000) and CAP (max splats, default 1500000).
# Out: $FS_ROOT/<project>/train/<job>/{ply,renders,stats,ckpts}. Bring back with download.sh.
# Worked if: the eval PSNR in stats/ and the images in renders/ look right.
set -euo pipefail
if ! type module >/dev/null 2>&1; then source /etc/profile; fi
: "${PROJECT:?submit with PROJECT=<project> (see submit.sh)}"
STEPS="${STEPS:-30000}"
CAP="${CAP:-1500000}"

module load python/3.13.5
module load "${CUDA_MODULE:-cuda}"
# shellcheck source=/dev/null
source "$HOME/venvs/capture/bin/activate"

W="/farmshare/user_data/$USER/capture/$PROJECT"
[[ -f "$W/sparse/0/images.bin" ]] || { echo "FAILED: $W/sparse/0 missing; sfm.sbatch (or align.py) first" >&2; exit 1; }

# Flag spellings checked against tyro 1.0.17 with simple_trainer's config shape: booleans are switches
# (--no-normalize-world-space; "--normalize_world_space False" is rejected), underscores and hyphens both work.
# --data_factor 1: frames are already 1920 px; any other factor makes gsplat write a PNG copy of every image.
# --no-normalize-world-space: keep our metric renderer frame in the exported PLY.
# --disable_viewer: otherwise the trainer keeps a viewer alive and sleeps after training until the job times out.
python "$HOME/gsplat/examples/simple_trainer.py" mcmc \
  --data_dir "$W" --data_factor 1 --no-normalize-world-space --antialiased \
  --strategy.cap-max "$CAP" --max_steps "$STEPS" --eval_steps "$STEPS" --save_steps "$STEPS" \
  --save_ply --ply_steps "$STEPS" --disable_viewer \
  --result_dir "$W/train/$SLURM_JOB_ID"
