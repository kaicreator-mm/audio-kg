set -euo pipefail
umask 077
D="$HOME/audio-kg-full-two-r10/operator/music-flamingo-qualification-v1"
cd "$D"
exec 9>>"$D/download.lock";flock -n 9 || exit 20
export HF_HOME="$D/hf-cache" HF_HUB_DISABLE_TELEMETRY=1 HF_HUB_DISABLE_XET=1 HF_HUB_DOWNLOAD_TIMEOUT=90 PYTHONDONTWRITEBYTECODE=1
exec "$HOME/audio-kg-full-two-r10/omni/venv/bin/python" -B -u "$D/download.py"
