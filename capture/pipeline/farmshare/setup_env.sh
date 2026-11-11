#!/bin/bash -l
# One-time FarmShare setup: venv ~/venvs/capture with torch, pycolmap-cuda12 and gsplat (pinned, with our mask
# patch) in ~/gsplat. Run inside an interactive GPU shell, so the CUDA build sees a GPU:
#
#   srun -p gpu --gres=gpu:1 --time=1:00:00 --pty bash
#   bash $FS_ROOT/pipeline/farmshare/setup_env.sh          # (FS_ROOT = /farmshare/user_data/$USER/capture)
#
# Environment: CUDA_MODULE (default "cuda"; set e.g. cuda/12.8 to the highest 12.x that `module avail cuda` lists,
# and record it in FACTS.md), TORCH_CUDA_ARCH_LIST (default 8.9; set to the GPU's compute capability from
# first_login_check.sh).
# Worked if: the last line prints the GPU name and "True" (pycolmap sees CUDA).
set -euo pipefail
if ! type module >/dev/null 2>&1; then source /etc/profile; fi

HERE="$(cd "$(dirname "$0")" && pwd)"
GSPLAT_COMMIT=512d366b67073d77ca099ede742683c165dfc23b
VENV="$HOME/venvs/capture"

module load python/3.13.5
module load "${CUDA_MODULE:-cuda}"
module list

python3 -m venv "$VENV"
# shellcheck source=/dev/null
source "$VENV/bin/activate"
pip install --upgrade pip setuptools wheel ninja
# torch and torchvision from the CUDA 12.8 index, before anything else can pull a different build.
pip install torch==2.9.1 torchvision==0.24.1 --index-url https://download.pytorch.org/whl/cu128

if [[ ! -d "$HOME/gsplat" ]]; then
  git clone https://github.com/nerfstudio-project/gsplat "$HOME/gsplat"
fi
cd "$HOME/gsplat"
git fetch origin
git checkout --force "$GSPLAT_COMMIT"
git submodule update --init --recursive
git apply "$HERE/gsplat_masks.patch"      # examples/datasets/colmap.py: load W/masks/<image>.png
# --no-build-isolation: the CUDA extensions (gsplat, and fused-ssim etc. in the requirements) must build against the
# torch installed above, not a fresh one pip would fetch into an isolated build environment.
export TORCH_CUDA_ARCH_LIST="${TORCH_CUDA_ARCH_LIST:-8.9}"
pip install --no-build-isolation "$HOME/gsplat"
pip install --no-build-isolation -r "$HOME/gsplat/examples/requirements.txt"

# gsplat's requirements pull the CPU `pycolmap`, which installs the same module as pycolmap-cuda12: replace it.
pip uninstall -y pycolmap
pip install --force-reinstall --no-deps pycolmap-cuda12==4.2.1
pip install numpy opencv-python-headless pillow plyfile

python -c "import gsplat, pycolmap, torch; print(torch.cuda.get_device_name(), pycolmap.has_cuda)"
