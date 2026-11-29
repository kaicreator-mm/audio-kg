#!/bin/bash
# Explicit user/controller invocation only. No installation or scheduling in runner.
set -euo pipefail
umask 077
SRC=$(cd "$(dirname "$0")" && pwd)
ROOT="${1:?absolute private root}"; DATE="${2:?YYYY-MM-DD}"; MODE="${3:?cpu|gpu}"; shift 3
[[ "$ROOT" = /* ]] || exit 2
export TZ=Asia/Yangon
[[ $(date +%F) == "$DATE" && $(date +%H) =~ ^0[0-5]$ ]] || { echo WINDOW_CLOSED; exit 0; }
[[ -x "$ROOT/venv/bin/python" ]] || { echo CPU_SETUP_REQUIRED; exit 1; }
(cd "$SRC" && sha256sum -c SHA256SUMS)
mkdir -p "$ROOT/work" "$ROOT/logs" "$ROOT/cache"
export TMPDIR="$ROOT/work" NUMBA_CACHE_DIR="$ROOT/cache" OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 NUMEXPR_NUM_THREADS=2
# Refresh each invocation; immutable metadata source IDs + content hash. Source changes require refresh.
exec 7>"$ROOT/entry.lock"; flock -n 7 || { echo PIPELINE_ALREADY_RUNNING; exit 0; }
"$ROOT/venv/bin/python" "$SRC/acoustic.py" inventory --remote bba_gdrive:Music/MM/audio --manifest "$ROOT/manifest.private.json"
"$ROOT/venv/bin/python" "$SRC/unified.py" --root "$ROOT" --manifest "$ROOT/manifest.private.json" --mode "$MODE" --date "$DATE" "$@" | tee -a "$ROOT/logs/night-$DATE.log"
