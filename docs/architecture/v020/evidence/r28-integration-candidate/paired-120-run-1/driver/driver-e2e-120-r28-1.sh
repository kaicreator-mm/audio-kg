#!/usr/bin/env bash
# Paired <=120 s run on V100 at the integration head: the paired end-to-end
# synthetic run on the two sealed <=120 s tracks (4 s, 96 s) under the
# standard-120 plan (stage-major-synthetic/2), on the R28 branch at its
# sealed code head, under the mandatory conditions of its own admission. Not
# to be started before that admission. Why this run: the earlier paired
# <=120 s run (e2e-r23-3) was made at the R23 head; every one of the fifteen
# pinned scripts and four shared_pipeline modules have changed since, and the
# current bytes have shown whole-input equality across arms on the GPU only
# at 152 s and 360 s.
# Derived from the driver of the long paired run; only identities, paths and
# the words that name them changed.
#   1 exact identity: the clone is already at CODE_HEAD (no checkout, no fetch,
#     no download, no install); the sealed contract and fixtures are
#     re-hashed from real bytes; a mismatch is a refusal, not a result
#   2 stage-major arm first, then original-isolated; one arm per entry
#     invocation; sequential; units retired / GPU idle / locks free / RAM and
#     disk checked between arms; a failing second arm is a kept result, not a
#     retry trigger
#   3 warm-up = the completed cpu-only-validation-120; its NUMBA_CACHE_DIR
#     ($R/scratch/numba-cache) is kept unchanged for both measured arms. If
#     the cache changed since that validation, one fresh cpu-validate pass runs
#     first. The listing, size and a content digest of the cache are recorded
#     before and after every arm; any change during the first arm means a
#     cold-cache asymmetry: the pairing is invalid and the second arm is not
#     started. No --warmup, no full-arm warm-up.
#   4 sealed per-phase limits of the contract, unchangeable (the entry)
#   5 the four public locks, taken non-blocking by the entry itself for each
#     arm and held through its foreground completion (the entry runs in this
#     driver's foreground; the driver is started detached on the host with a
#     pid file so that a local disconnect cannot kill a measured arm); three
#     idle readings before each model phase (inside the entry); MT must have
#     no active or scheduled work before the first arm; a held lock, busy or
#     unknown host means no dispatch
#   6 evidence kept per arm and per phase by the entry, then compare
#   7 the operator readback is a separate script after this one
#   8 any failure stops the run; no retry, no fallback, no parameter change
# Every step is gated on the previous exit code.
#   usage (on the host): bash <this file> "<admission comment url>" <label>
#   rehearsal:           PRECHECK_ONLY=1 bash <this file> none precheck-<n>
#     runs the host-state, idle, lock and identity code on the real host and
#     stops before any warm-up or arm; its files carry the precheck label.
set -ux
ADMISSION="${1:?admission receipt url}"; LABEL="${2:?label}"
R=/home/cc/audio-kg-full-two-r10/operator/research-r28
CPU_PY=/home/cc/audio-kg-mm-pilot-v1/manual-two.vpXAbJ/venv/bin/python
CODE_HEAD=914110e7952762cef3195e4e1aaea7bb0b69f237; CODE_TREE=3f8fc78fda3a4588a130fc3a66205b4225803de9
CONTRACT=$R/contract-120       # the standard-120 seal at the integration head; contract-long stays untouched and unrun on the GPU
FIXTURES=$R/fixtures-120   # the <=120 s pair, regenerated with this head's generator at the seal (same WAV bytes as the R23 fixtures)
VALID=$R/cpu-only-validation-120   # the warm-up (CPU phases only), made under that contract
SCRATCH=$R/scratch            # holds only the numba cache; condition 3 keeps it unchanged
CSHA=a26cffe389691e26dd10329c0d5ecfef92bd7e869988a251ef5771ad0f09f10b
PSHA=e72b718df11633122df7ac6334d8f7d6b8d0254514c541696859d21178343c13
FSHA=d51fc5464ffeea575155d172f3949e228661da092c2b3cd084bd35b2d3b34e1a
VSHA=a2baceb29f7a28a477e1f739894d1c6bad6b974b1a62c6153363d3138e2a63a8
GSHA=e16a9eb66a313ee82687e96fedda3973a22d96f8e4cecb63e720a2ee33d88547
WAVS="7d71410533945bcdcebec234f41771ce4abde777ca56e52db072a8a1ece9a63e dc1ed2c37f686f2392fb4f789277f2e20448e0fffceaafd2b56fcf847150c5e5"
E2E=$R/e2e; RUNS=$E2E/runs; EV=$E2E/evidence
umask 077
echo "ADMISSION=$ADMISSION LABEL=$LABEL start=$(date -u +%FT%TZ) driver_pid=$$"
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
cache_state () {  # listing, size and a content digest of the numba cache (file times excluded)
  local out="$EV/$LABEL-cache-$1.txt" n
  n=$(find "$SCRATCH/numba-cache" -type f -newer "$VALID/report.json" 2>/dev/null | wc -l)
  { echo "utc=$(date -u +%FT%TZ) dir=$SCRATCH/numba-cache newer_than_validation_report=$n"
    find "$SCRATCH/numba-cache" -type f -printf '%s %p\n' | sort -k2 | while read -r s p; do echo "$s $(sha256sum "$p" | cut -c1-64) ${p#$SCRATCH/}"; done
  } > "$out" 2>&1
  CACHE_FILES=$(grep -c '^[0-9]' "$out"); CACHE_BYTES=$(awk '/^[0-9]/{s+=$1}END{printf "%d",s}' "$out")
  CACHE_DIGEST=$(grep '^[0-9]' "$out" | sha256sum | cut -c1-64); CACHE_NEWER=$n
  echo "CACHE $1 files=$CACHE_FILES bytes=$CACHE_BYTES digest=$CACHE_DIGEST newer_than_validation_report=$n"
}
mkdir -m 700 -p "$E2E" 2>/dev/null || true; chmod 700 "$E2E"; mkdir -m 700 -p "$RUNS" "$EV"
host_state > "$EV/$LABEL-00-precheck.log" 2>&1
cat "$EV/$LABEL-00-precheck.log"
idle_ok || abort "host not idle or MT work present/unknown before the first arm"
# 1 exact identity: the clone stays as it is
[ "$(git -C "$R/repo" rev-parse HEAD)" = "$CODE_HEAD" ] || abort "clone is not at CODE_HEAD"
[ "$(git -C "$R/repo" rev-parse 'HEAD^{tree}')" = "$CODE_TREE" ] || abort "clone tree"
[ -z "$(git -C "$R/repo" status --porcelain)" ] || abort "clone not clean"
[ "$(sha256sum "$CONTRACT/config.json" | cut -d' ' -f1)" = "$CSHA" ] || abort "config pin"
[ "$(sha256sum "$CONTRACT/plan.json" | cut -d' ' -f1)" = "$PSHA" ] || abort "plan pin"
[ "$(sha256sum "$FIXTURES/manifest.json" | cut -d' ' -f1)" = "$FSHA" ] || abort "fixture manifest pin"
[ "$(sha256sum "$VALID/report.json" | cut -d' ' -f1)" = "$VSHA" ] || abort "warm-up validation report pin"
[ "$(sha256sum "$VALID/guards.jsonl" | cut -d' ' -f1)" = "$GSHA" ] || abort "warm-up validation guards pin"
# The repository copies of the sealed config, plan and fixture manifest were committed after CODE_HEAD, so they
# are not in this clone; the controller recomputed their blobs at the review head (equal to CSHA, PSHA and FSHA).
# The contract and the fixtures on the host are pinned by the hashes above.
[ "$(sha256sum "$FIXTURES/synthetic-a.wav" "$FIXTURES/synthetic-b.wav" | cut -d' ' -f1 | sort)" = "$(echo $WAVS | tr ' ' '\n' | sort)" ] || abort "sealed WAV pin"
cd "$R/repo/tools/music-analysis/research" || abort "cd"
CUDA_VISIBLE_DEVICES='' "$CPU_PY" -B stage_major_fixtures.py verify --root "$FIXTURES" > "$EV/$LABEL-01-fixtures-verify.json" 2>&1 || abort "fixture verify"
echo "CHECKPOINT identity ok $(date -u +%FT%TZ)"
COMMON=(--config "$CONTRACT/config.json" --config-sha "$CSHA" --plan "$CONTRACT/plan.json" --plan-sha "$PSHA" --fixtures "$FIXTURES" --scratch "$SCRATCH")
# 3 warm-up and the cache precondition
cache_state pre-check
if [ "${PRECHECK_ONLY:-0}" = 1 ]; then   # rehearsal on the real host: the same host-state, idle, lock and identity code, no arm
  for f in "$HOME/.cache/v100-shared-lease/lease.lock" "$HOME/.cache/mt-pruning/r23-admissions/pipeline.lock" "$HOME/.cache/mt-pruning/r23-admissions/batch.lock" "$HOME/audio-kg-full-two-r10/manual-full.lock"; do lock_free "$f"; echo "PRECHECK lock $(basename "$f") rc=$? (0 free, 1 held, 2 unknown)"; done
  host_state; idle_ok && echo "PRECHECK idle rule satisfied" || echo "PRECHECK NOT IDLE"
  echo "PRECHECK_ONLY done $(date -u +%FT%TZ)"; exit 0
fi
if [ "$CACHE_NEWER" != 0 ]; then
  echo "CACHE_PRECONDITION changed since the validation: one fresh cpu-validate pass first"
  mkdir -m 700 -p "$E2E/warm"
  [ -e "$E2E/warm/$LABEL-cpu" ] && abort "warm-up dir exists"
  timeout 2400 "$CPU_PY" -B stage_major_run.py cpu-validate --config "$CONTRACT/config.json" --config-sha "$CSHA" --plan "$CONTRACT/plan.json" --plan-sha "$PSHA" --fixtures "$FIXTURES" --out "$E2E/warm/$LABEL-cpu" --scratch "$SCRATCH" > "$EV/$LABEL-02-warm-cpu.log" 2>&1 || abort "fresh warm-up cpu-validate failed"
  tail -c 300 "$EV/$LABEL-02-warm-cpu.log"; echo
  idle_ok || abort "host not idle after warm-up"
else
  echo "CACHE_PRECONDITION unchanged since cpu-only-validation-120: that validation is the warm-up; no further pass"
fi
cache_state initial   # the state both arms must see unchanged
[ "$CACHE_NEWER" = 0 ] || abort "numba cache still changing"
arm () {  # one invocation of the sealed entry; the entry takes the four locks itself and holds them through its foreground completion
  local arm="$1"
  [ -e "$RUNS/$LABEL-$arm" ] && abort "run dir exists for $arm"
  [ -e "$EV/$LABEL-$arm" ] && abort "evidence dir exists for $arm"
  idle_ok || abort "host not idle before $arm"
  cache_state "before-$arm"
  [ "$CACHE_DIGEST" = "$CACHE0" ] || abort "numba cache differs from the state before the first arm before $arm (cold-cache asymmetry); no dispatch"
  timeout 5400 "$CPU_PY" -B stage_major_run.py run --arm "$arm" "${COMMON[@]}" --root "$RUNS/$LABEL-$arm" --evidence "$EV/$LABEL-$arm" > "$EV/$LABEL-run-$arm.log" 2>&1
  local rc=$?; echo "RUN_${arm}_EXIT=$rc"; tail -c 700 "$EV/$LABEL-run-$arm.log"; echo
  [ "$rc" = 0 ] || abort "arm $arm did not complete (exit $rc); evidence kept, no retry"
  cache_state "after-$arm"
}
CACHE0=$(grep '^[0-9]' "$EV/$LABEL-cache-initial.txt" | sha256sum | cut -c1-64)
# 2 stage-major first
arm stage-major
[ "$CACHE_DIGEST" = "$CACHE0" ] || abort "numba cache changed during the first arm: cold-cache asymmetry, the pairing is invalid; evidence kept, the second arm is not started"
host_state > "$EV/$LABEL-03-between-arms.log" 2>&1
cat "$EV/$LABEL-03-between-arms.log"
idle_ok || abort "host not idle between arms; second arm does not start"
echo "CHECKPOINT first arm ok $(date -u +%FT%TZ)"
arm original-isolated
echo "CHECKPOINT second arm ok $(date -u +%FT%TZ)"
# 6 compare over the two measured reports and the sealed plan (only when the cache never changed: a symmetric pairing)
if [ "$CACHE_DIGEST" = "$CACHE0" ]; then PAIRING_CACHE=symmetric; else PAIRING_CACHE=INVALID_CACHE_CHANGED; fi
echo "PAIRING_CACHE=$PAIRING_CACHE"
if [ "$PAIRING_CACHE" = symmetric ]; then
  timeout 300 "$CPU_PY" -B stage_major_run.py compare --candidate "$EV/$LABEL-stage-major/report.json" --baseline "$EV/$LABEL-original-isolated/report.json" --plan "$CONTRACT/plan.json" --out "$EV/$LABEL-compare.json" > "$EV/$LABEL-04-compare.log" 2>&1
  echo "COMPARE_EXIT=$?"; tail -c 600 "$EV/$LABEL-04-compare.log"; echo
else
  echo "COMPARE_SKIPPED: pairing invalid ($PAIRING_CACHE)"
fi
host_state > "$EV/$LABEL-05-end.log" 2>&1
cat "$EV/$LABEL-05-end.log"
idle_ok && echo "END_STATE idle" || echo "END_STATE not idle"
sha256sum "$EV/$LABEL-stage-major/report.json" "$EV/$LABEL-original-isolated/report.json" "$EV/$LABEL-compare.json" 2>/dev/null
echo "CHECKPOINT done $(date -u +%FT%TZ)"
