#!/bin/bash
set -euo pipefail
umask 077
ROOT="${1:?root}"; DATE="${2:?date}"; MANIFEST="${3:?private acoustic manifest}"
cd "$ROOT"; export TZ=Asia/Yangon
[[ $(date +%F) == "$DATE" && $(date +%H) =~ ^0[0-5]$ ]] || { echo WINDOW_CLOSED; exit 0; }
# Serialize with existing acoustic night job. Other GPU jobs not using this lock
# cannot be excluded atomically; explicit owner coordination remains necessary.
exec 9>"$HOME/audio-kg-mm-pilot-v1/pilot.lock"
flock -n 9 || { echo ACOUSTIC_PILOT_BUSY; exit 0; }
exec 8>"$ROOT/gpu.lock"; flock -n 8 || { echo GPU_PILOT_BUSY; exit 0; }
[[ -x venv/bin/python && -s model-receipt.json && -s "$MANIFEST" ]] || { echo SETUP_OR_MANIFEST_MISSING; exit 1; }
[[ ! -e "night-$DATE.attempt" ]] || { echo ATTEMPT_ALREADY_RECORDED; exit 0; }
mkdir -p work logs; export TMPDIR="$ROOT/work" OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2
venv/bin/python -c 'import pathlib,sys;from gpu_pipeline import guard,verify_models; p=pathlib.Path.cwd();verify_models(p);guard(p,sys.argv[1])' "$DATE"
printf '%s STARTED\n' "$(date -Is)" >"night-$DATE.attempt"
trap 'rc=$?; printf "%s exit=%s\n" "$(date -Is)" "$rc" >>"night-$DATE.attempt"' EXIT
# First attempt bounded to five tracks; timeout children with whole job cancellation.
venv/bin/python gpu_pipeline.py --root "$ROOT" --manifest "$MANIFEST" --date "$DATE" --limit 5 | tee -a "logs/night-$DATE.log"
