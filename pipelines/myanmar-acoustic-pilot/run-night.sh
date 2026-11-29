#!/bin/bash
# One bounded pilot invocation, only within requested local night. No GPU allocations.
set -euo pipefail
umask 077
ROOT="${1:?private workspace required}"
DATE="${2:?YYYY-MM-DD night date required}"
cd "$ROOT"
export TZ=Asia/Yangon
[[ "$(date +%F)" == "$DATE" && "$(date +%H)" =~ ^0[0-5]$ ]] || { echo WINDOW_CLOSED; exit 0; }
exec 9>"$ROOT/pilot.lock"
flock -n 9 || { echo AUDIO_PILOT_ALREADY_RUNNING; exit 0; }
[[ ! -e "$ROOT/night-$DATE.attempt" ]] || { echo NIGHT_ATTEMPT_ALREADY_RECORDED; exit 0; }
idle() {
  [[ -z "$(nvidia-smi --query-compute-apps=pid --format=csv,noheader,nounits)" ]] || return 1
  nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader,nounits | awk -F, 'NF!=2 || $1>512 || $2>5 {bad=1} END{exit !(NR==1 && !bad)}'
}
idle || { echo GPU_BUSY_OR_UNKNOWN; exit 0; }
# Persistent private work directory, not crowded /tmp; do not touch other projects.
free_k=$(df -Pk "$ROOT" | awk 'NR==2 {print $4}')
[[ "$free_k" -ge 12582912 ]] || { echo DISK_GUARD; exit 0; }
mkdir -p "$ROOT/work" "$ROOT/cache" "$ROOT/logs"
export TMPDIR="$ROOT/work" NUMBA_CACHE_DIR="$ROOT/cache" OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 NUMEXPR_NUM_THREADS=2 PIP_NO_CACHE_DIR=1
# One attempt per night; no silent repeated installation or analysis after failure.
printf '%s\n' "$(date -Is) STARTED" >"$ROOT/night-$DATE.attempt"
trap 'rc=$?; printf "%s exit=%s\n" "$(date -Is)" "$rc" >>"$ROOT/night-$DATE.attempt"' EXIT
exec > >(tee -a "$ROOT/logs/night-$DATE.log") 2>&1
PY="$HOME/miniconda3/envs/mt-pruning/bin/python"
# Use the installed interpreter only; never install into or modify MT-Pruning's environment.
"$PY" -c 'import sys; assert sys.version_info[:2]==(3,13)'
if [[ ! -x "$ROOT/venv/bin/python" ]]; then "$PY" -m venv "$ROOT/venv"; fi
"$ROOT/venv/bin/python" -m pip install --disable-pip-version-check --only-binary=:all: -r "$ROOT/requirements.txt"
"$ROOT/venv/bin/python" -m pip check
idle || { echo GPU_BUSY_AFTER_SETUP; exit 1; }
"$ROOT/venv/bin/python" -m unittest -v test_pipeline.py
"$ROOT/venv/bin/python" pipeline.py inventory --remote bba_gdrive:Music/MM/audio --manifest "$ROOT/manifest.private.json"
nice -n 10 "$ROOT/venv/bin/python" pipeline.py batch --manifest "$ROOT/manifest.private.json" --db "$ROOT/observations.private.sqlite" --work "$ROOT/work" --limit 30 --min-free-gib 12 --night-date "$DATE"
