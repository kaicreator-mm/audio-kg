set -euo pipefail
umask 077
D="$HOME/audio-kg-full-two-r10/operator/moss-music-qualification-v1"
cd "$D"
exec 9>>"$HOME/.cache/v100-shared-lease/lease.lock"; flock -n 9 || { echo SHARED_LEASE_BUSY; exit 20; }
exec 8>>"$HOME/.cache/mt-pruning/r23-admissions/pipeline.lock"; flock -n 8 || { echo MT_PIPELINE_BUSY; exit 20; }
exec 7>>"$HOME/.cache/mt-pruning/r23-admissions/batch.lock"; flock -n 7 || { echo MT_BATCH_BUSY; exit 20; }
exec 6>>"$HOME/audio-kg-full-two-r10/manual-full.lock"; flock -n 6 || { echo AUDIO_LEASE_BUSY; exit 20; }
test -z "$(nvidia-smi --query-compute-apps=pid --format=csv,noheader,nounits)"
sleep 2
test -z "$(nvidia-smi --query-compute-apps=pid --format=csv,noheader,nounits)"
export CUDA_VISIBLE_DEVICES=0 PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
sha256sum -c "$D/source-code.sha256sums"
"$D/venv/bin/python" -B -u "$D/conditioning-diagnostic.py"
nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader
