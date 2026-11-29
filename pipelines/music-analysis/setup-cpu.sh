#!/bin/bash
# Dedicated CPU env: installation only, does not run corpus or GPU work.
set -euo pipefail
umask 077
cd "$(dirname "$0")"
ROOT="${1:?private absolute runtime root}"
[[ "$ROOT" = /* ]] || exit 2
mkdir -p "$ROOT/work"; chmod 700 "$ROOT"
[[ $(df -Pk "$ROOT" | awk 'NR==2{print $4}') -ge 15728640 ]] || { echo DISK_GUARD; exit 1; }
export TMPDIR="$ROOT/work" PIP_NO_CACHE_DIR=1 CUDA_VISIBLE_DEVICES=""
PY="$HOME/miniconda3/envs/mt-pruning/bin/python"
"$PY" -I -c 'import sys; assert sys.version_info[:2]==(3,13)'
[[ -x "$ROOT/venv/bin/python" ]] || "$PY" -m venv "$ROOT/venv"
"$ROOT/venv/bin/python" -m pip install --disable-pip-version-check --only-binary=:all: -r requirements-cpu.txt
"$ROOT/venv/bin/python" -m pip check
"$ROOT/venv/bin/python" -B -m unittest -v test_unified.py test_multilingual.py test_knowledge_runtime.py test_knowledge_audio.py test_knowledge_semantic.py test_r5_remediation.py test_r7_remediation.py test_r9_remediation.py
