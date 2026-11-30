#!/usr/bin/env bash
# Live pre-dispatch gates for the #214 synthetic-only Whisper residency run.
# Every gate here comes from #214/7283518536 and #214/7283518536's recovery
# confirmation #214/7284631119. The parent script re-checks most of them itself;
# this is the operator-side proof that the conditions held immediately before
# dispatch. Prints one JSON verdict, exit 0 only when every gate passed.
#
# Usage: residency_gates.sh ROOT DIR PLAN_SHA256 REVIEW REVIEW_SHA256 DATE CPU_PYTHON
set -uo pipefail
ROOT=${1:?root};DIR=${2:?dir};PLAN=${3:?plan sha};REVIEW=${4:?review};REVIEW_SHA=${5:?review sha};DAY=${6:?date};PY=${7:?cpu python}
S=$ROOT/operator/whisper-boundary-196/pipelines/music-analysis
G=$ROOT/pipelines/myanmar-vocal-asr-pilot
SCRIPT=$ROOT/operator/research-r4/residency_probe.py
GATES=();FAILS=()
sha(){ sha256sum "$1" 2>/dev/null | cut -d' ' -f1; }
pin(){ # name file expected
  local actual;actual=$(sha "$2")
  if [[ $actual == "$3" ]]; then GATES+=("\"$1\":\"PASS\""); else GATES+=("\"$1\":\"FAIL\""); FAILS+=("$1=$actual"); fi
}
pin PROFILE "$ROOT/profile.private.json" f23139e8420984b7ac834d481376a3b7369f15a86108c23a001f56a13f3aaab4
pin MANIFEST "$S/SHA256SUMS" 9d0228327532c440fa82b034c61cc0a7ba60f287cf3c3988f57c58914255b6fa
pin RECEIPT "$G/model-receipt.json" 8960ce3107a4ab496175c819f958767f1a1efa7e61d5696900c5f76f02c73b6d
pin WORKERS "$S/workers.py" 7537618b9e4d4901c02a7db289c76ae5a0189daec975b6796d3b7fb2f5eaae2e
pin VERIFIER "$G/gpu_pipeline.py" 42ce5ede4296c6efc5a99704cd5012b0f87436f9baec1b53acaef89fcd49aed5
pin SCRIPT "$SCRIPT" e59f6104a0b7e576295675274563131dbf24079d6676d761d964dc3cda79555b
pin PLAN "$DIR/plan.private.json" "$PLAN"
pin REVIEW "$REVIEW" "$REVIEW_SHA"
gate(){ # name rc
  if [[ $2 == 0 ]]; then GATES+=("\"$1\":\"PASS\""); else GATES+=("\"$1\":\"FAIL\""); FAILS+=("$1"); fi
}
if (cd "$S" && sha256sum -c SHA256SUMS --quiet >/dev/null 2>&1); then gate producer_files 0; else gate producer_files 1; fi
# No previous attempt: no result, no admission/dispatch residue, no live process for this plan.
residue=$(ls "$DIR" 2>/dev/null | grep -E 'residency-result|dispatch|admission|terminal|synthetic-residency-' | paste -sd, -)
procs=$(pgrep -af 'residency_probe.py' | grep -v residency_gates | grep -vc '^$')
[[ -z $residue && ${procs:-0} -eq 0 ]]; gate fresh $?
# Offline plan verify with the exact deployed script in the qualified CPU interpreter.
"$PY" -B "$SCRIPT" verify --root "$ROOT" --dir "$DIR" --plan-sha "$PLAN" >/dev/null 2>&1; gate plan_verify $?
# Offline model/package verification in the qualified Whisper interpreter (CUDA hidden).
CUDA_VISIBLE_DEVICES='' "$G/venv/bin/python" -B -c "import sys,pathlib;sys.path[:0]=['$S','$G'];from gpu_pipeline import verify_models;verify_models(pathlib.Path('$G'));import torch,importlib.metadata as m;assert sys.version_info[:2]==(3,10);assert torch.__version__=='2.7.1+cu118' and m.version('openai-whisper')=='20250625';print('MODEL_OK')" 2>&1 | grep -q MODEL_OK; gate model_verify $?
# Window/day and >=45 minutes before both window end and local midnight (Asia/Yangon 00:00-24:00).
now=$(TZ=Asia/Yangon date +%s);local_day=$(TZ=Asia/Yangon date +%F);midnight=$(TZ=Asia/Yangon date -d 'tomorrow 00:00' +%s);remain_min=$(( (midnight-now)/60 ))
[[ $local_day == "$DAY" && $remain_min -ge 45 ]]; gate window $?
# Disk >= 12GiB, GPU qualified/idle, common project lock acquirable, tree supervision available.
free=$(df -B1 --output=avail "$ROOT" | awk 'NR==2{print $1}');(( free >= 12*1024**3 )); gate disk $?
name=$(nvidia-smi --query-gpu=name --format=csv,noheader | head -1);used=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | head -1 | tr -d ' ');apps=$(nvidia-smi --query-compute-apps=pid --format=csv,noheader,nounits | grep -c .)
[[ $name == 'Tesla V100-SXM2-16GB' && ${used:-1} -eq 0 && ${apps:-1} -eq 0 ]]; gate gpu_idle $?
flock -n "$ROOT/manual-full.lock" true 2>/dev/null; gate lock $?
systemctl --user is-system-running >/dev/null 2>&1; gate tree_supervision $?
if (( ${#FAILS[@]} )); then verdict=FAIL; else verdict=PASS; fi
printf '{"format":"whisper-residency-live-gates/1","verdict":"%s","failures":"%s","plan_sha256":"%s","review_sha256":"%s","date":"%s","local_day":"%s","minutes_to_midnight":%s,"free_bytes":%s,"gpu":"%s","gpu_used_mib":%s,"gpu_compute_apps":%s,"gates":{%s}}\n' \
  "$verdict" "${FAILS[*]:-}" "$PLAN" "$REVIEW_SHA" "$DAY" "$local_day" "$remain_min" "$free" "$name" "${used:-}" "${apps:-}" "$(printf '%s,' "${GATES[@]}" | sed 's/,$//')"
[[ $verdict == PASS ]]
