set -euo pipefail
umask 077
D="$HOME/audio-kg-full-two-r10/operator/music-flamingo-qualification-v1"
cd "$D"
export PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4
(
exec 9>>"$HOME/.cache/v100-shared-lease/lease.lock"; flock -n 9 || exit 20
exec 8>>"$HOME/.cache/mt-pruning/r23-admissions/pipeline.lock"; flock -n 8 || exit 20
exec 7>>"$HOME/.cache/mt-pruning/r23-admissions/batch.lock"; flock -n 7 || exit 20
exec 6>>"$HOME/audio-kg-full-two-r10/manual-full.lock"; flock -n 6 || exit 20
test -z "$(nvidia-smi --query-compute-apps=pid --format=csv,noheader,nounits)"
test "$(nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader,nounits | tr -d ' ')" = "0,0"
CUDA_VISIBLE_DEVICES=0 "$D/venv/bin/python" -B -u "$D/text-diagnostic.py" NF4
)
# CPU-only reference after releasing GPU locks; require ample host memory.
test "$(awk '/MemAvailable:/{print $2}' /proc/meminfo)" -gt 48000000
CUDA_VISIBLE_DEVICES="" "$D/venv/bin/python" -B -u "$D/text-diagnostic.py" FP32
