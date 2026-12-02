#!/usr/bin/env bash
# usage: bash akg-probe-run.sh <label> <research dir (wsl path)> <out log>
set -u
label="$1"; R="$2"; out="$3"
cd "$R" && env OMP_NUM_THREADS=8 OPENBLAS_NUM_THREADS=8 python3 -B /mnt/c/xDev/kAiCreator/_tmp/akg-harness-thread-probe.py "$R" > "$out" 2>&1; echo "PROBE $label EXIT=$?" | tee -a "$out"
