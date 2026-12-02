#!/usr/bin/env bash
# Second real-song sequence on V100: the three contents of #202, under the
# readmission of kaicreator-mm/audio-kg#230 (the conditions of #228 carried
# forward, amended there for the fixed entry and the third seal). The first
# sequence (real-r27-1) stopped at its warm-up on a NameError of the entry's
# admitted path; nothing of it is reused. Not to be started before the #230
# readmission exists, and after whatever pre-dispatch evidence it requires.
#   1 private admission receipt bound to the code head, the tree, the sealed
#     config and exactly the three admitted content hashes (max_tracks 3);
#     selection of the same three, in the order that gives track ids
#   2 acquisition only by stage_major_admitted_fetch.py: verify mode, then
#     fetch mode (live provider stat before and after each copy, retrieved
#     bytes SHA256 equal to the admitted content hash, MD5 equal to the
#     provider's, temporary downloads removed, opaque names); the tool takes
#     manual-full.lock itself
#   3 the admitted plan built by make_admitted_plan for this config, bound to
#     the receipt
#   4 the CPU-side validation on the real sources IS the warm-up (the entry
#     takes the four public locks itself); its NUMBA_CACHE_DIR is kept for
#     both measured arms, listed and digested before and after every arm
#   5 one paired run, stage-major then original-isolated, whole songs, one
#     model at a time; checks between arms; a failing second arm is a kept
#     result, not a retry trigger
#   6 compare over the two measured reports and the admitted plan
#   7 any failure stops the batch with its evidence kept: no retry, no
#     fallback, no parameter change
# The readback, the deletion of the audio bytes and the sanitized evidence
# are separate steps after this driver. Everything this driver writes stays
# on the authorized host: its logs name content hashes.
#   usage: bash <this file> <label> <admission comment id> <sha256 of the admission comment body>
set -ux
LABEL="${1:?label}"; COMMENT_ID="${2:?admission comment id}"; COMMENT_SHA="${3:?sha256 of the admission comment body}"
R=/home/cc/audio-kg-full-two-r10/operator/research-r27
ROOT=/home/cc/audio-kg-full-two-r10
CPU_PY=/home/cc/audio-kg-mm-pilot-v1/manual-two.vpXAbJ/venv/bin/python
CODE_HEAD=2a1c8f3fa75396d2cc89f49191a8d4ea7e104f07; CODE_TREE=5117b4d5b03088f8adab7f29ff662710ac3bfd4c
CONTRACT=$R/contract-long-3
CSHA=f49c1091aae918aee9394df25efb9fd2565c836c59f6adc8a0f3f81b29160b74
SCOPE_SHA=e8daf456cd054657f1d631b9e3e7967f1ea3a34493a2425f3be3cdd8eb036734
ISSUE=230
SCRATCH=$R/scratch            # holds only the numba cache
REAL=$R/real/$LABEL; SRC=$REAL/sources; EV=$REAL/evidence; RUNS=$REAL/runs; WARM=$REAL/warm
umask 077
echo "ISSUE=#$ISSUE COMMENT=$COMMENT_ID LABEL=$LABEL start=$(date -u +%FT%TZ) driver_pid=$$"
abort () { echo "ABORT: $* ($(date -u +%FT%TZ))"; exit 2; }
host_state () {  # read-only host facts
  echo "--- host $(date -u +%FT%TZ)"
  nvidia-smi --query-gpu=name,memory.used,memory.total,utilization.gpu --format=csv,noheader
  echo "compute_apps=$(nvidia-smi --query-compute-apps=pid --format=csv,noheader,nounits | grep -c .)"
  for f in "$HOME/.cache/v100-shared-lease/lease.lock" "$HOME/.cache/mt-pruning/r23-admissions/pipeline.lock" "$HOME/.cache/mt-pruning/r23-admissions/batch.lock" "$HOME/audio-kg-full-two-r10/manual-full.lock"; do
    if lock_free "$f"; then echo "LOCK FREE $(basename "$f")"; elif [ "$?" = 1 ]; then echo "LOCK HELD $(basename "$f")"; else echo "LOCK UNKNOWN $(basename "$f")"; fi
  done
  echo "akg_units=$(systemctl --user list-units --type=service --all --no-legend --plain 2>/dev/null | grep -c 'akg-integrated')"
  echo "mt_units=$(systemctl --user list-units --type=service --type=scope --type=timer --all --no-legend --plain 2>/dev/null | grep -c -E '^(r[0-9]+[-_]|mt-|mt_)')"
  echo "mt_timers=$(systemctl --user list-timers --all --no-legend 2>/dev/null | grep -c -E 'r[0-9]+[-_]|mt-')"
  echo "mt_procs=$(ps -eo args | grep -E '/\.cache/mt-pruning/|/envs/mt-pruning/|mt-pruning-platform' | grep -vc grep)"
  echo "running_units=$(systemctl --user list-units --type=service --type=scope --state=running --no-legend --plain 2>/dev/null | awk '{print $1}' | tr '\n' ',')"
  echo "lease_last=$(tail -1 "$HOME/.cache/v100-shared-lease/history.ndjson" | cut -c1-160)"
  free -g | sed -n 2p; df -h "$R" | tail -1
}
lock_free () {  # 0 = free, 1 = held, 2 = unknown (missing or unreadable); never creates or removes a lock file
  local f="$1"
  [ -e "$f" ] || return 2
  ( exec 7<"$f" && flock -n 7 ) 2>/dev/null
  case $? in 0) return 0;; 1) return 1;; *) return 2;; esac
}
idle_ok () {  # exit 0 only when nothing of ours or another project is active
  [ "$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | head -1 | tr -d ' ')" = 0 ] || return 1
  [ "$(nvidia-smi --query-compute-apps=pid --format=csv,noheader,nounits | grep -c .)" = 0 ] || return 1
  # Memory is zero and no process holds the GPU. A utilization reading above
  # zero may still be NVML's time average right after our own phase: re-sample
  # it a bounded number of times (observation only) before calling it busy.
  local i u
  for i in $(seq 1 20); do
    u=$(nvidia-smi --query-gpu=utilization.gpu --format=csv,noheader,nounits | head -1 | tr -d ' '); [ "$u" = 0 ] && break
    sleep 0.5
    [ "$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | head -1 | tr -d ' ')" = 0 ] || return 1
    [ "$(nvidia-smi --query-compute-apps=pid --format=csv,noheader,nounits | grep -c .)" = 0 ] || return 1
  done
  [ "$u" = 0 ] || return 1
  [ "$(systemctl --user list-units --type=service --all --no-legend --plain 2>/dev/null | grep -c 'akg-integrated')" = 0 ] || return 1
  [ "$(systemctl --user list-units --type=service --type=scope --type=timer --state=running,activating --no-legend --plain 2>/dev/null | grep -c -E '^(r[0-9]+[-_]|mt-|mt_)')" = 0 ] || return 1
  [ "$(ps -eo args | grep -E '/\.cache/mt-pruning/|/envs/mt-pruning/|mt-pruning-platform' | grep -vc grep)" = 0 ] || return 1
  for f in "$HOME/.cache/v100-shared-lease/lease.lock" "$HOME/.cache/mt-pruning/r23-admissions/pipeline.lock" "$HOME/.cache/mt-pruning/r23-admissions/batch.lock" "$HOME/audio-kg-full-two-r10/manual-full.lock"; do lock_free "$f" || return 1; done
  [ "$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo)" -ge 14 ] || return 1
  [ "$(df -B1 --output=avail "$R" | awk 'NR==2{print int($1/1073741824)}')" -ge 12 ] || return 1
  return 0
}
cache_state () {  # listing, size and a content digest of the numba cache (file times excluded), against the warm-up's report
  local out="$EV/cache-$1.txt" n
  n=$(find "$SCRATCH/numba-cache" -type f -newer "$WARM/cpu/report.json" 2>/dev/null | wc -l)
  { echo "utc=$(date -u +%FT%TZ) dir=$SCRATCH/numba-cache newer_than_warm_up_report=$n"
    find "$SCRATCH/numba-cache" -type f -printf '%s %p\n' | sort -k2 | while read -r s p; do echo "$s $(sha256sum "$p" | cut -c1-64) ${p#$SCRATCH/}"; done
  } > "$out" 2>&1
  CACHE_FILES=$(grep -c '^[0-9]' "$out"); CACHE_BYTES=$(awk '/^[0-9]/{s+=$1}END{printf "%d",s}' "$out")
  CACHE_DIGEST=$(grep '^[0-9]' "$out" | sha256sum | cut -c1-64); CACHE_NEWER=$n
  echo "CACHE $1 files=$CACHE_FILES bytes=$CACHE_BYTES digest=$CACHE_DIGEST newer_than_warm_up_report=$n"
}
[ -e "$REAL" ] && abort "the batch directory exists; a batch is never overwritten"
mkdir -m 700 -p "$R/real" 2>/dev/null || true; chmod 700 "$R/real"; mkdir -m 700 -p "$REAL" && chmod 700 "$REAL"; mkdir -m 700 -p "$EV" "$RUNS" "$WARM"
host_state > "$EV/00-precheck.log" 2>&1
cat "$EV/00-precheck.log"
idle_ok || abort "host not idle or MT work present/unknown before the batch"
# exact identity: the clone stays as it is
[ "$(git -C "$R/repo" rev-parse HEAD)" = "$CODE_HEAD" ] || abort "clone is not at CODE_HEAD"
[ "$(git -C "$R/repo" rev-parse 'HEAD^{tree}')" = "$CODE_TREE" ] || abort "clone tree"
[ -z "$(git -C "$R/repo" status --porcelain)" ] || abort "clone not clean"
[ "$(sha256sum "$CONTRACT/config.json" | cut -d' ' -f1)" = "$CSHA" ] || abort "config pin"
cd "$R/repo/tools/music-analysis/research" || abort "cd"
echo "CHECKPOINT identity ok $(date -u +%FT%TZ)"
# 1 the private admission receipt and the selection: the three contents of the #202 intake, in that intake's order
"$CPU_PY" -B - "$ROOT" "$REAL" "$ISSUE" "$COMMENT_ID" "$COMMENT_SHA" "$CODE_HEAD" "$CODE_TREE" "$CSHA" "$SCOPE_SHA" > "$EV/01-receipt.json" 2>&1 <<'PYEOF' || { tail -c 600 "$EV/01-receipt.json"; abort "receipt and selection"; }
import json,pathlib,sys
base,real,issue,comment_id,comment_sha,head,tree,csha,scope_sha=sys.argv[1:]
sys.path.insert(0,str(pathlib.Path.cwd()))
import stage_major_admitted as adm
from materialize_reference import select,pinned
from stage_major import read_json,require,sha
real=pathlib.Path(real);base=pathlib.Path(base);a=base/'operator/reference-authority-204'
scope=pinned(a/'scope.private.json',scope_sha)
rows,profile=select(base,scope)
m='a1-three-intake-201/manifest.private.json'   # the #202 intake, pinned by the accepted scope
ids={v['id'] for v in pinned(base/m,scope['pins'][m])['audio']}
picked=[r for r in rows if r['id'] in ids];require(len(picked)==3,'the #202 intake holds three contents')
contents=[r['content_sha'] for r in picked]
receipt={'format':adm.RECEIPT,'repo':'kaicreator-mm/audio-kg','issue':int(issue),'comment_id':comment_id,'comment_sha256':comment_sha,'expected':contents,'head':head,'tree':tree,'config_sha256':csha,'max_tracks':3}
rp=real/'admission.json';sp=real/'selection.json'
rp.write_text(json.dumps(receipt,sort_keys=True,separators=(',',':')),encoding='utf-8');sp.write_text(json.dumps({'format':'akg-admitted-selection/1','contents':contents},sort_keys=True,separators=(',',':')),encoding='utf-8')
rp.chmod(0o600);sp.chmod(0o600);adm.check_receipt(read_json(rp),csha,head,tree)   # the receipt is for exactly this code and config
print(json.dumps({'status':'RECEIPT_AND_SELECTION_WRITTEN','tracks':len(contents),'bytes':sum(r['size'] for r in picked),'receipt_sha256':sha(rp),'selection_sha256':sha(sp)},sort_keys=True))
PYEOF
tail -c 400 "$EV/01-receipt.json"; echo
LINE=$(tail -1 "$EV/01-receipt.json"); RSHA=$(printf '%s' "$LINE" | sed -n 's/.*"receipt_sha256": *"\([0-9a-f]\{64\}\)".*/\1/p'); SSHA=$(printf '%s' "$LINE" | sed -n 's/.*"selection_sha256": *"\([0-9a-f]\{64\}\)".*/\1/p')   # json.dumps default separators put a space after the colon
[ "${#RSHA}" = 64 ] && [ "${#SSHA}" = 64 ] || abort "receipt or selection hash not reported"
echo "RECEIPT_SHA=$RSHA SELECTION_SHA=$SSHA"
FETCH=(--root "$ROOT" --scope-sha256 "$SCOPE_SHA" --admission "$REAL/admission.json" --admission-sha256 "$RSHA" --config-sha256 "$CSHA" --expect-head "$CODE_HEAD" --expect-tree "$CODE_TREE" --selection "$REAL/selection.json" --selection-sha256 "$SSHA" --out "$SRC" --date "$(TZ=Asia/Yangon date +%F)")
# 2 acquisition: verify mode (no transfer), then fetch mode (the tool holds manual-full.lock itself)
"$CPU_PY" -B stage_major_admitted_fetch.py "${FETCH[@]}" --mode verify > "$EV/02-fetch-verify.log" 2>&1 || { tail -c 400 "$EV/02-fetch-verify.log"; abort "fetch verify"; }
cat "$EV/02-fetch-verify.log"; echo
idle_ok || abort "host not idle before the fetch"
timeout 1500 "$CPU_PY" -B stage_major_admitted_fetch.py "${FETCH[@]}" --mode fetch > "$EV/03-fetch.log" 2>&1 || { tail -c 400 "$EV/03-fetch.log"; abort "fetch: nothing adopted, no silent replacement"; }
grep -c "^SOURCE_HASH_VERIFIED" "$EV/03-fetch.log" | sed 's/^/sources_verified=/'
tail -1 "$EV/03-fetch.log" | sed 's/"admission_sha256": *"[0-9a-f]*", *"selection_sha256": *"[0-9a-f]*"/"admission_and_selection_hashes":"recorded"/'; echo
echo "source root entries: $(ls -A "$SRC" | wc -l) (three opaque audio files and the manifest)"
echo "CHECKPOINT acquired $(date -u +%FT%TZ)"
# 3 the admitted plan, bound to the receipt
"$CPU_PY" -B stage_major_config.py plan --config "$CONTRACT/config.json" --config-sha "$CSHA" --manifest "$SRC/manifest.json" --admission "$REAL/admission.json" --admission-sha "$RSHA" --out "$REAL/plan.json" > "$EV/04-plan-build.json" 2>&1 || { tail -c 600 "$EV/04-plan-build.json"; abort "plan build"; }
PSHA=$(sha256sum "$REAL/plan.json" | cut -d' ' -f1); echo "PLAN_SHA=$PSHA"
grep -o '"format":"stage-major-admitted/1"' "$REAL/plan.json" | head -1
# C.4 of #228 (S2 condition 3 amendment), kept under #230: the binding both ways, at CODE_HEAD, CPU-only. The right receipt passed plan construction above;
# a wrong-head copy of the same receipt must be refused before any plan is written.
"$CPU_PY" -B - "$REAL/admission.json" "$REAL/admission-wrong-head.json" <<'PYEOF' || abort "wrong-head receipt copy"
import json,pathlib,sys
a=json.loads(pathlib.Path(sys.argv[1]).read_bytes());a['head']='0'*64;a['tree']='0'*64   # everything else identical: the code identity is the only difference
p=pathlib.Path(sys.argv[2]);p.write_text(json.dumps(a,sort_keys=True,separators=(',',':')),encoding='utf-8');p.chmod(0o600)
PYEOF
"$CPU_PY" -B stage_major_config.py plan --config "$CONTRACT/config.json" --config-sha "$CSHA" --manifest "$SRC/manifest.json" --admission "$REAL/admission-wrong-head.json" --admission-sha "$(sha256sum "$REAL/admission-wrong-head.json" | cut -d' ' -f1)" --out "$REAL/plan-refused.json" > "$EV/04b-plan-wrong-head-refused.log" 2>&1
RC_WH=$?; echo "WRONG_HEAD_PLAN_EXIT=$RC_WH (must be non-zero)"; tail -c 300 "$EV/04b-plan-wrong-head-refused.log"; echo
[ "$RC_WH" != 0 ] || abort "a wrong-head receipt produced a plan"
grep -q "admission is not for this code and config" "$EV/04b-plan-wrong-head-refused.log" || abort "the wrong-head receipt was not refused with the required reason"
[ ! -e "$REAL/plan-refused.json" ] || abort "a plan file was written for the wrong-head receipt"
echo "BINDING_PROBE right_receipt=PLAN_BUILT wrong_head_receipt=REFUSED $(date -u +%FT%TZ)"
# 4 the CPU-side validation on the real sources is the warm-up (the entry takes the four locks itself)
COMMON=(--config "$CONTRACT/config.json" --config-sha "$CSHA" --plan "$REAL/plan.json" --plan-sha "$PSHA" --fixtures "$SRC" --admission "$REAL/admission.json" --admission-sha "$RSHA" --scratch "$SCRATCH")
idle_ok || abort "host not idle before the warm-up"
timeout 3600 "$CPU_PY" -B stage_major_run.py cpu-validate "${COMMON[@]}" --out "$WARM/cpu" > "$EV/05-warm-cpu.log" 2>&1 || { tail -c 600 "$EV/05-warm-cpu.log"; abort "warm-up cpu-validate on the admitted sources"; }
tail -c 300 "$EV/05-warm-cpu.log"; echo
echo "warm report sha=$(sha256sum "$WARM/cpu/report.json" | cut -c1-64)"
idle_ok || abort "host not idle after the warm-up"
echo "CHECKPOINT warm-up ok $(date -u +%FT%TZ)"
cache_state initial
[ "$CACHE_NEWER" = 0 ] || abort "numba cache still changing after the warm-up"
arm () {  # one invocation of the sealed entry; the entry takes the four locks itself and holds them through its foreground completion
  local arm="$1"
  [ -e "$RUNS/$arm" ] && abort "run dir exists for $arm"
  [ -e "$EV/$arm" ] && abort "evidence dir exists for $arm"
  idle_ok || abort "host not idle before $arm"
  cache_state "before-$arm"
  [ "$CACHE_DIGEST" = "$CACHE0" ] || abort "numba cache differs from the state after the warm-up before $arm (cold-cache asymmetry); no dispatch"
  timeout 7200 "$CPU_PY" -B stage_major_run.py run --arm "$arm" "${COMMON[@]}" --root "$RUNS/$arm" --evidence "$EV/$arm" > "$EV/run-$arm.log" 2>&1
  local rc=$?; echo "RUN_${arm}_EXIT=$rc"; tail -c 500 "$EV/run-$arm.log"; echo
  [ "$rc" = 0 ] || abort "arm $arm did not complete (exit $rc); evidence kept, no retry"
  cache_state "after-$arm"
}
CACHE0=$(grep '^[0-9]' "$EV/cache-initial.txt" | sha256sum | cut -c1-64)
# 5 stage-major first
arm stage-major
[ "$CACHE_DIGEST" = "$CACHE0" ] || abort "numba cache changed during the first arm: cold-cache asymmetry, the pairing is invalid; evidence kept, the second arm is not started"
host_state > "$EV/06-between-arms.log" 2>&1
cat "$EV/06-between-arms.log"
idle_ok || abort "host not idle between arms; second arm does not start"
echo "CHECKPOINT first arm ok $(date -u +%FT%TZ)"
arm original-isolated
echo "CHECKPOINT second arm ok $(date -u +%FT%TZ)"
# 6 compare
if [ "$CACHE_DIGEST" = "$CACHE0" ]; then PAIRING_CACHE=symmetric; else PAIRING_CACHE=INVALID_CACHE_CHANGED; fi
echo "PAIRING_CACHE=$PAIRING_CACHE"
if [ "$PAIRING_CACHE" = symmetric ]; then
  timeout 300 "$CPU_PY" -B stage_major_run.py compare --candidate "$EV/stage-major/report.json" --baseline "$EV/original-isolated/report.json" --plan "$REAL/plan.json" --out "$EV/compare.json" > "$EV/07-compare.log" 2>&1
  echo "COMPARE_EXIT=$?"; tail -c 400 "$EV/07-compare.log"; echo
else
  echo "COMPARE_SKIPPED: pairing invalid ($PAIRING_CACHE)"
fi
host_state > "$EV/08-end.log" 2>&1
cat "$EV/08-end.log"
idle_ok && echo "END_STATE idle" || echo "END_STATE not idle"
echo "CHECKPOINT done $(date -u +%FT%TZ)"
