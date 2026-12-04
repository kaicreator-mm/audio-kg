#!/bin/bash
# Bounded one-shot execution. No shared GPU lease is held while checkpoint downloads.
set -euo pipefail
umask 077
D="$HOME/audio-kg-full-two-r10/operator/moss-music-qualification-v1"
cd "$D"
exec 5>>"$D/controlled-run.lock"
flock -n 5 || { echo CONTROLLER_ALREADY_RUNNING; exit 21; }
test ! -e "$D/moss-results.json"
test ! -e "$D/moss-results.partial.json"
export PYTHONDONTWRITEBYTECODE=1 HF_HOME="$D/hf-cache" HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 OMP_NUM_THREADS=1
deadline=$((SECONDS+10800))
echo CHECKPOINT_READINESS_GATE_NO_GPU_LEASE
while ! "$D/venv/bin/python" -B -c 'import json,pathlib; p=pathlib.Path("weights-receipt.json"); j=json.loads(p.read_text()); assert j["revision"]=="bf0bacb6ef934296b3cea5d0dd36b2dfbf719c3a"; assert sum(1 for x in j["files"] if x["file"].endswith(".safetensors"))==4; assert all((pathlib.Path("weights")/x["file"]).stat().st_size==x["bytes"] for x in j["files"])' >/dev/null 2>&1; do
  if [ "$SECONDS" -ge "$deadline" ]; then echo CHECKPOINT_READINESS_TIMEOUT; exit 22; fi
  sleep 30
done
sha256sum -c "$D/source-code.sha256sums"
# Resource admission only after complete download receipt.
exec 9>>"$HOME/.cache/v100-shared-lease/lease.lock"; flock -n 9 || { echo SHARED_LEASE_BUSY; exit 20; }
exec 8>>"$HOME/.cache/mt-pruning/r23-admissions/pipeline.lock"; flock -n 8 || { echo MT_PIPELINE_BUSY; exit 20; }
exec 7>>"$HOME/.cache/mt-pruning/r23-admissions/batch.lock"; flock -n 7 || { echo MT_BATCH_BUSY; exit 20; }
exec 6>>"$HOME/audio-kg-full-two-r10/manual-full.lock"; flock -n 6 || { echo AUDIO_LEASE_BUSY; exit 20; }
test -z "$(nvidia-smi --query-compute-apps=pid --format=csv,noheader,nounits)"
sleep 2
test -z "$(nvidia-smi --query-compute-apps=pid --format=csv,noheader,nounits)"
test "$(nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader,nounits | tr -d ' ')" = "0,0"
export CUDA_VISIBLE_DEVICES=0
echo CHECKPOINT_READY_GPU_LEASE_ACQUIRED
timeout 1800 "$D/venv/bin/python" -B -u "$D/qualification-v2.py" run "$D"
nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader
