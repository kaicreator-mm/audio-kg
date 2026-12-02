#!/usr/bin/env bash
# R27 CPU-side validation only, under the contract the seal already wrote.
# CPU phases of both arms on the 152 s and 360 s synthetic fixtures, GPU
# phases as stand-ins. CPU only; no GPU; no model load; no real song.
# The entry takes the four public locks itself; nothing is held around it.
#   usage: akg-v100-r27-validate.sh <code head> <code tree> <config sha> <plan sha> [suffix=long]
set -ux
HEAD_SHA="${1:?code head}"; TREE_SHA="${2:?code tree}"; CSHA="${3:?config sha}"; PSHA="${4:?plan sha}"; S="${5:-long}"
R27=/home/cc/audio-kg-full-two-r10/operator/research-r27
FIX=/home/cc/audio-kg-full-two-r10/operator/research-r25/fixtures-long-2
CPU_PY=/home/cc/audio-kg-mm-pilot-v1/manual-two.vpXAbJ/venv/bin/python
umask 077
abort () { echo "ABORT: $* ($(date -u +%FT%TZ))"; exit 2; }
[ "$(stat -c %a "$R27")" = "700" ] || abort "the r27 directory must be private"
[ -e "$R27/cpu-only-validation-$S" ] && abort "validation dir $S exists"
[ "$(git -C "$R27/repo" rev-parse HEAD)" = "$HEAD_SHA" ] && [ "$(git -C "$R27/repo" rev-parse 'HEAD^{tree}')" = "$TREE_SHA" ] || abort identity
[ -z "$(git -C "$R27/repo" status --porcelain)" ] || abort "clone not clean"
[ "$(sha256sum "$R27/contract-long/config.json" | cut -c1-64)" = "$CSHA" ] || abort "config pin"
[ "$(sha256sum "$R27/contract-long/plan.json" | cut -c1-64)" = "$PSHA" ] || abort "plan pin"
echo "CHECKPOINT identity ok $(date -u +%FT%TZ)"
export CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1
cd "$R27/repo/tools/music-analysis/research" || abort cd
timeout 2400 "$CPU_PY" -B stage_major_run.py cpu-validate --config "$R27/contract-long/config.json" --config-sha "$CSHA" --plan "$R27/contract-long/plan.json" --plan-sha "$PSHA" --fixtures "$FIX" --out "$R27/cpu-only-validation-$S" --scratch "$R27/scratch" > "$R27/cpu-only-validation-$S.log" 2>&1
RC=$?; echo "CPU_VALIDATE_LONG_EXIT=$RC"; tail -c 600 "$R27/cpu-only-validation-$S.log"; echo
[ "$RC" = 0 ] || abort "cpu-only validation under the long plan"
echo "report_long_sha=$(sha256sum "$R27/cpu-only-validation-$S/report.json" | cut -c1-64) guards_long_sha=$(sha256sum "$R27/cpu-only-validation-$S/guards.jsonl" | cut -c1-64)"
echo "tracked modifications: $(git -C "$R27/repo" status --porcelain --untracked-files=no | wc -l) untracked: $(git -C "$R27/repo" status --porcelain | wc -l)"
echo "gpu=$(nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader | tr -d ' ') akg_units=$(systemctl --user list-units --type=service --all --no-legend --plain 2>/dev/null | grep -c 'akg-integrated')"
echo "CHECKPOINT done $(date -u +%FT%TZ)"
