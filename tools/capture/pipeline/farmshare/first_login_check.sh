#!/bin/bash -l
# Run once on the FarmShare login node (rice): prints the cluster facts the docs no longer state, then submits a
# 5-minute GPU job that prints the GPU-side facts into first_login_gpu-<job>.out. Paste both outputs into
# tools/capture/pipeline/farmshare/FACTS.md by hand.
#
#   bash first_login_check.sh
set -euo pipefail
# `module` is a shell function set up by the login profile; load it if this shell did not.
if ! type module >/dev/null 2>&1; then source /etc/profile; fi

section() { printf '\n== %s\n' "$*"; }

section hostname
hostname
section "GPU partition: nodes, GPUs, CPUs, memory, time limit"
sinfo -p gpu -o "%N %G %c %m %l"
section "QOS limits"
sacctmgr -nP show qos format=name,maxwall,maxtrespu,maxjobspu,maxsubmitpu
section "my associations"
sacctmgr -nP show assoc "user=$USER" format=account,partition,qos
section "disk"
df -h "$HOME" "/farmshare/user_data/$USER" "/scratch/users/$USER" 2>/dev/null || true
section quota
quota -s 2>/dev/null || true
section "modules (python, cuda)"
module avail python cuda 2>&1 | tail -20 || true

section "submitting the GPU check job"
sbatch --partition=gpu --gres=gpu:1 --time=00:05:00 --mem=8G --job-name=first_login_gpu \
  --output="first_login_gpu-%j.out" \
  --wrap 'bash -lc "nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv; module load cuda; nvcc --version; df -h /tmp"'
echo "When it has run: cat first_login_gpu-<job id>.out"
