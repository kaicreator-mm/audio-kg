#!/bin/bash
# Explicit user/controller invocation only. No installation or scheduling in runner.
set -euo pipefail
umask 077
SRC=$(cd "$(dirname "$0")" && pwd)
ROOT="${1:?absolute private root}"; DATE="${2:?YYYY-MM-DD}"; MODE="${3:?cpu|gpu}"; PROFILE="${4:?profile file}"; shift 4
[[ "$ROOT" = /* ]] || exit 2
[[ -x "$ROOT/venv/bin/python" ]] || { echo CPU_SETUP_REQUIRED; exit 1; }
(cd "$SRC" && sha256sum -c SHA256SUMS)
"$ROOT/venv/bin/python" "$SRC/language_profile.py" "$PROFILE" window "$DATE" || { echo WINDOW_CLOSED_OR_INVALID_PROFILE; exit 1; }
# Local profiles must use local_prepare/local_plan and the explicit producer/controller.
if "$ROOT/venv/bin/python" -B -c 'import json,sys;sys.exit(0 if json.load(open(sys.argv[1])).get("source_kind")=="local" else 1)' "$PROFILE"; then
  echo LOCAL_PROFILE_USE_EXPLICIT_LOCAL_PIPELINE
  exit 2
fi
mkdir -p "$ROOT/work" "$ROOT/logs" "$ROOT/cache"
export TMPDIR="$ROOT/work" NUMBA_CACHE_DIR="$ROOT/cache" OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 NUMEXPR_NUM_THREADS=2
# Explicit selected manifest + pinned content must be supplied in "$@". Inventory is a separate admission task.
exec 7>"$ROOT/entry.lock"; flock -n 7 || { echo PIPELINE_ALREADY_RUNNING; exit 0; }
"$ROOT/venv/bin/python" "$SRC/unified.py" --root "$ROOT" --profile "$PROFILE" --mode "$MODE" --date "$DATE" "$@" | tee -a "$ROOT/logs/night-$DATE.log"
