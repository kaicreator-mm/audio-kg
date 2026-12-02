#!/usr/bin/env bash
# The harness's second run on V100: engine_gpu_differential.py at CODE_HEAD,
# which binds its numeric environment to the run's children, over the two
# sealed <=120 s synthetic tracks of e2e-r23-3, under the mandatory conditions
# of its own admission (audio-kg: the review of the first run and of the
# binding). The first run (harness-1, 2026-12-02) mismatched at its first
# track because the harness then computed the original engine under the
# host's sixteen BLAS threads while the run's children had one. Differences
# from the driver of the first run:
#   - the clone is the same directory, advanced from a bundle to CODE_HEAD
#     before this driver starts (the clone step runs only if it did not exist)
#   - before the invocation the entry itself runs in --check-only mode with
#     the GPU hidden (identity, thread binding, pool check, run read-back,
#     plan); anything but exit 0 and no output directory stops the run
#   - GPU memory, utilization and compute apps are sampled every ~0.5 s
#     while the harness is alive (the first run took no sample during its
#     work, so its GPU peak is unknown)
#   - the harness report's thread environment is checked after the run
#   1 exact identity: the clone at CODE_HEAD in its own directory (created from
#     a bundle, advanced from bundles; no network, no fetch, no download, no
#     install; the clone has no remote); HEAD, tree and clean status recorded;
#     every pin re-hashed from real bytes before the run
#   2 shape: one invocation of the harness in its own session (process group);
#     this driver holds the four locks around it and waits for it. The harness
#     has no pause point between its two tracks, so the driver watches the
#     harness report from outside: when the first track's entry appears it
#     freezes the harness's process group (SIGSTOP), takes the guard snapshot
#     while frozen, and resumes it (SIGCONT) only if everything is idle; a busy
#     or unknown reading ends the run there (SIGTERM, evidence kept). Timing is
#     not a result of this run (D.3), so the freeze touches no claimed value.
#   3 cache: its own NUMBA_CACHE_DIR, listed with size and digest before and
#     after the run; no warm-up
#   4 no per-phase limits; one outer wall bound of 3600 s on the invocation
#     (safety only; the workers keep their own 900 s timeout and guards)
#   5 the four public locks, opened read-only (never created or removed),
#     taken non-blocking all-or-none; three idle checks after acquisition;
#     guard snapshots before the invocation, between tracks and after it;
#     RAM >= 14 GiB and disk >= 12 GiB at every check; MT timers count as
#     scheduled work
#   6 evidence: the harness out directory (report, both ledgers per track),
#     the run log with the summary line, the guard snapshots, the cache
#     listings, the identity record (clone HEAD/tree/status and every pin,
#     the knowledge overlay sha256 written out explicitly)
#   7 the operator readback is a separate script after this one
#   8 any failure stops the run; no retry, no fallback, no parameter change
# Every step is gated on the previous exit code. PYTHONDONTWRITEBYTECODE is
# exported for the whole driver so that no child writes a cache into the clone
# (the repository does not ignore __pycache__).
#   usage (on the host): bash <this file> "<admission comment url>" <label>
#   rehearsal:           PRECHECK_ONLY=1 bash <this file> none precheck-<n>
set -ux
ADMISSION="${1:?admission url}"; LABEL="${2:?label}"
B=/home/cc/audio-kg-full-two-r10
D=$B/operator/research-r25-harness; REPO=$D/repo; E2E=$D/e2e; EV=$E2E/evidence; RUNS=$E2E/runs
CPU_PY=/home/cc/audio-kg-mm-pilot-v1/manual-two.vpXAbJ/venv/bin/python
CODE_HEAD=502697ceaacca1f463d88851fb0c223f2021b801; CODE_TREE=16b3b63da624592d6c07867f049e55372e99032c
BUNDLE=$D/incoming/akg-r25-harness-3.bundle; BUNDLE_SHA=23c4a28990b727163ff1f2f162199b93f4e0fa01211ab2a40fd1ee5ff6c7ade4   # only if the clone directory did not exist
RUN_REPORT=$B/operator/research-r23/e2e/evidence/e2e-r23-3-stage-major/report.json; RSHA=4dd1d56f12c395e5f8acb2dc16cf6be0526c04b4c77b603654c5af9d950f3856
CONFIG=$B/operator/research-r23/contract-3/config.json; CSHA=6a9a4edd0dfe15f82d73bb46d598e79bf0d7b75e9fe975b3aa16c4d7ca5fcc6b
FIXTURES=$B/operator/research-r23/fixtures; FSHA=29763cd498ba205c4a530a1da5d9a0ed8ae611d10605265040faf9659fe6b6b6
PROFILE=$B/operator/whisper-boundary-196/pipelines/music-analysis/profiles/my.json; PSHA=3c38dd6811e043e8c3555de79ad8dcf3722235b977c2e2c2efbec37c12d4c15b
GPU_ROOT=$B/pipelines/myanmar-vocal-asr-pilot; OMNI_ROOT=$B/omni
R1=8960ce3107a4ab496175c819f958767f1a1efa7e61d5696900c5f76f02c73b6d; R2=f636c98f8f83ce2ed7b3b2f6ce240ca3a2e35511ae04d98f5fd9308231d8fe40
HSHA=7b0e65947c155b1febf8744656ae13eb7ad68074a884e469b777c81536e2fae4   # the harness module, the CODE_HEAD blob (LF)
SUMS=9d0228327532c440fa82b034c61cc0a7ba60f287cf3c3988f57c58914255b6fa
OVERLAY=393d18458d389c9b246e64d279051357015080318d40b58b23460ecbf84d8ec4
WAV_A=7d71410533945bcdcebec234f41771ce4abde777ca56e52db072a8a1ece9a63e; WAV_B=dc1ed2c37f686f2392fb4f789277f2e20448e0fffceaafd2b56fcf847150c5e5
LOCKS=("$HOME/.cache/v100-shared-lease/lease.lock" "$HOME/.cache/mt-pruning/r23-admissions/pipeline.lock" "$HOME/.cache/mt-pruning/r23-admissions/batch.lock" "$B/manual-full.lock")
umask 077
export PYTHONDONTWRITEBYTECODE=1
echo "ADMISSION=$ADMISSION LABEL=$LABEL start=$(date -u +%FT%TZ) driver_pid=$$ PYTHONDONTWRITEBYTECODE=$PYTHONDONTWRITEBYTECODE"
abort () {  # any failure stops the run: locks released, one end snapshot, no retry
  echo "ABORT: $* ($(date -u +%FT%TZ))"
  [ -n "${SAMPLER:-}" ] && kill "$SAMPLER" 2>/dev/null
  [ "${#FD[@]}" -gt 0 ] && release
  if [ -d "$EV" ]; then host_state > "$EV/$LABEL-05-end.log" 2>&1; echo "END_STATE after abort (locks released above, or by this exit):"; tail -n 16 "$EV/$LABEL-05-end.log"; fi
  exit 2
}
h () { sha256sum "$1" | cut -d' ' -f1; }
lock_free () {  # 0 = free, 1 = held, 2 = unknown (missing or unreadable); never creates or removes a lock file
  local f="$1"
  [ -e "$f" ] || return 2
  ( exec 7<"$f" && flock -n 7 ) 2>/dev/null
  case $? in 0) return 0;; 1) return 1;; *) return 2;; esac
}
gpu_mem () { nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | head -1 | tr -d ' '; }
gpu_apps () { nvidia-smi --query-compute-apps=pid --format=csv,noheader,nounits | grep -c .; }
gpu_util () { nvidia-smi --query-gpu=utilization.gpu --format=csv,noheader,nounits | head -1 | tr -d ' '; }
akg_units () { systemctl --user list-units --type=service --all --no-legend --plain 2>/dev/null | grep -c 'akg-integrated'; }
mt_active () { systemctl --user list-units --type=service --type=scope --type=timer --state=running,activating --no-legend --plain 2>/dev/null | grep -c -E '^(r[0-9]+[-_]|mt-|mt_)'; }
mt_timers () { systemctl --user list-timers --all --no-legend 2>/dev/null | grep -c -E 'r[0-9]+[-_]|mt-'; }
mt_procs () { ps -eo args | grep -E '/\.cache/mt-pruning/|/envs/mt-pruning/|mt-pruning-platform' | grep -vc grep; }
host_resources () {  # RAM >= 14 GiB available, disk >= 12 GiB free
  local ram disk
  ram=$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo); disk=$(df -B1 --output=avail "$D" | awk 'NR==2{print int($1/1073741824)}')
  echo "ram_available_gib=$ram disk_avail_gib=$disk"
  [ "$ram" -ge 14 ] && [ "$disk" -ge 12 ]
}
idle_readings () {  # the guard semantics of #222: memory in use or a compute app is busy at once and never waited out; a utilization-only reading is re-sampled at most 40 x 0.25 s, every reading kept; never settling means busy
  local mem apps u readings="" i
  mem=$(gpu_mem); apps=$(gpu_apps)
  if [ "$mem" = 0 ] && [ "$apps" = 0 ]; then
    for i in $(seq 1 40); do u=$(gpu_util); readings="$readings$u"; [ "$u" = 0 ] && break; sleep 0.25; done
  else u=-1; fi
  echo "gpu_mem_mib=$mem compute_apps=$apps util_readings=[${readings// / }] util_last=$u"
  [ "$mem" = 0 ] && [ "$apps" = 0 ] && [ "$u" = 0 ]
}
idle_core () {  # exit 0 only when the GPU, the units and the other project are idle and the resources suffice (locks are not considered here: this driver holds them during the run)
  local ok=0 a m t p
  idle_readings && ok=1
  a=$(akg_units); m=$(mt_active); t=$(mt_timers); p=$(mt_procs)
  echo "akg_units=$a mt_active_units=$m mt_timers=$t mt_procs=$p"
  [ "$a" = 0 ] && [ "$m" = 0 ] && [ "$t" = 0 ] && [ "$p" = 0 ] || ok=0
  host_resources || ok=0
  [ "$ok" = 1 ]
}
idle_ok () {  # exit 0 only when nothing of ours or another project is active and the four locks are free
  idle_core || return 1
  local f
  for f in "${LOCKS[@]}"; do lock_free "$f" || return 1; done
  return 0
}
host_state () {  # read-only host facts
  echo "--- host $(date -u +%FT%TZ)"
  nvidia-smi --query-gpu=name,memory.used,memory.total,utilization.gpu --format=csv,noheader
  echo "compute_apps=$(gpu_apps)"
  for f in "${LOCKS[@]}"; do
    if lock_free "$f"; then echo "LOCK FREE $(basename "$f")"; elif [ "$?" = 1 ]; then echo "LOCK HELD $(basename "$f")"; else echo "LOCK UNKNOWN $(basename "$f")"; fi
  done
  echo "akg_units=$(akg_units)"
  echo "mt_units=$(systemctl --user list-units --type=service --type=scope --type=timer --all --no-legend --plain 2>/dev/null | grep -c -E '^(r[0-9]+[-_]|mt-|mt_)')"
  echo "mt_timers=$(mt_timers)"
  echo "mt_procs=$(mt_procs)"
  echo "running_units=$(systemctl --user list-units --type=service --type=scope --state=running --no-legend --plain 2>/dev/null | awk '{print $1}' | tr '\n' ',')"
  echo "lease_last=$(tail -1 "$HOME/.cache/v100-shared-lease/history.ndjson" | cut -c1-160)"
  free -g | sed -n 2p; df -h "$D" | tail -1
}
FD=()
acquire () {  # the four public locks, non-blocking, all-or-none, opened read-only (never created, never removed); held through the invocation by this driver
  local i f v
  for i in 0 1 2 3; do
    f=${LOCKS[$i]}
    if ! eval "exec {v}<'$f'" 2>/dev/null; then echo "LOCK UNKNOWN $(basename "$f") (cannot open)"; release; return 2; fi
    FD[$i]=$v
    if ! flock -n "$v"; then echo "LOCK HELD $(basename "$f")"; release; return 1; fi
    echo "LOCK HELD BY THIS DRIVER $(basename "$f") fd=$v"
  done
  echo "ALL FOUR LOCKS HELD by driver pid $$ since $(date -u +%FT%TZ) (shared, mt_pipeline, mt_batch, akg_manual)"
}
release () { local i; for i in 0 1 2 3; do [ -n "${FD[$i]:-}" ] && eval "exec ${FD[$i]}<&-"; done; FD=(); echo "LOCKS RELEASED $(date -u +%FT%TZ)"; }
cache_state () {  # listing, size and a content digest of this run's own numba cache
  local out="$EV/$LABEL-cache-$1.txt"
  { echo "utc=$(date -u +%FT%TZ) dir=$NUMBA"; find "$NUMBA" -type f -printf '%s %p\n' 2>/dev/null | sort -k2 | while read -r s p; do echo "$s $(h "$p") ${p#$NUMBA/}"; done; } > "$out" 2>&1
  echo "CACHE $1 files=$(grep -c '^[0-9]' "$out") bytes=$(awk '/^[0-9]/{s+=$1}END{printf "%d",s}' "$out") digest=$(grep '^[0-9]' "$out" | sha256sum | cut -c1-64)"
}
py310_sweep () {  # every module the harness can import, parsed under the Python 3.10 grammar (the GPU children's interpreter); read-only
  "$CPU_PY" -B - "$REPO" <<'PY'
import ast,pathlib,sys
r=pathlib.Path(sys.argv[1]);fs=[r/'tools/music-analysis/research/engine_gpu_differential.py']+sorted((r/'pipelines/music-analysis').rglob('*.py'))
bad=[]
for f in fs:
    try:ast.parse(f.read_text(encoding='utf-8'),feature_version=(3,10))
    except SyntaxError as e:bad.append(str(f.relative_to(r))+':'+str(e.lineno))
print('files',len(fs),'parsed_under_3_10_grammar',len(fs)-len(bad),'not_parsed',bad)
PY
}
check_only () {  # the entry itself before its first track, GPU hidden: identity, thread binding, pool check, run read-back, plan; no output directory
  local rc
  CUDA_VISIBLE_DEVICES='' "$CPU_PY" -B "$REPO/tools/music-analysis/research/engine_gpu_differential.py" --run-report "$RUN_REPORT" --report-sha256 "$RSHA" --config "$CONFIG" --config-sha256 "$CSHA" \
    --fixtures "$FIXTURES" --out "$RUNS/$LABEL-check-only" --producer "$REPO/pipelines/music-analysis" --gpu-root "$GPU_ROOT" --omni-root "$OMNI_ROOT" \
    --profile "$PROFILE" --profile-sha256 "$PSHA" --check-only > "$EV/$LABEL-check-only.out" 2>&1; rc=$?
  sed "s#$REPO#<clone>#g" "$EV/$LABEL-check-only.out" | cut -c1-1500
  echo "CHECK_ONLY exit=$rc (0 expected) output_directory_created=$([ -e "$RUNS/$LABEL-check-only" ] && echo yes || echo no)"
  [ "$rc" = 0 ] && [ ! -e "$RUNS/$LABEL-check-only" ] && grep -q '"status": "ENGINE_GPU_DIFFERENTIAL_CHECK_ONLY"' "$EV/$LABEL-check-only.out"
}
gpu_sampler () {  # one line per sample while the harness is alive
  while :; do echo "$(date -u +%FT%TZ) mem_mib=$(gpu_mem) util=$(gpu_util) compute_apps=$(gpu_apps)"; sleep 0.5; done
}
gpu_summary () { awk -F'mem_mib=' '/mem_mib=/{split($2,a," ");m=a[1]+0;if(m>mx)mx=m;n++} END{printf "samples=%d max_mem_mib=%d",n,mx}' "$GPU_SAMPLES"; }
thread_environment () {  # what the harness report says it ran under
  "$CPU_PY" -B - "$OUT/report.json" <<'PY'
import json,sys
r=json.load(open(sys.argv[1]));t=r.get('thread_environment') or {}
want={k:'1' for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMBA_NUM_THREADS','NUMEXPR_NUM_THREADS')}
ok=t.get('adopted')==want and t.get('pools')==[['openblas',1]] and len(t.get('phases',[]))==7
print('thread_environment adopted=%s phases=%d pools=%s -> %s'%(json.dumps(t.get('adopted'),sort_keys=True),len(t.get('phases',[])),t.get('pools'),'THREAD_ENVIRONMENT_OK' if ok else 'THREAD_ENVIRONMENT_UNEXPECTED'))
PY
}
mkdir -m 700 -p "$D" 2>/dev/null || true; chmod 700 "$D"; mkdir -m 700 -p "$E2E" 2>/dev/null || true; chmod 700 "$E2E"; mkdir -m 700 -p "$EV" "$RUNS"
host_state > "$EV/$LABEL-00-precheck.log" 2>&1; cat "$EV/$LABEL-00-precheck.log"
idle_ok || abort "host not idle or MT work present/scheduled/unknown before the run: no dispatch"
[ -e "$RUNS/$LABEL" ] && abort "run dir exists"
# 1 exact identity: the clone at CODE_HEAD (created from a bundle the first time, advanced from bundles since; no remote)
if [ ! -d "$REPO" ]; then
  [ "$(h "$BUNDLE")" = "$BUNDLE_SHA" ] || abort "bundle sha"
  git clone --quiet --no-checkout "$BUNDLE" "$REPO" > "$EV/$LABEL-01-clone.log" 2>&1 || { cat "$EV/$LABEL-01-clone.log"; abort "clone failed"; }
  git -C "$REPO" checkout --quiet --detach "$CODE_HEAD" >> "$EV/$LABEL-01-clone.log" 2>&1 || abort "checkout of CODE_HEAD failed"
  git -C "$REPO" remote remove origin >> "$EV/$LABEL-01-clone.log" 2>&1 || abort "remote removal failed"   # no remote: nothing can be fetched into this clone
  echo "clone created from $(basename "$BUNDLE") sha256 $BUNDLE_SHA at $(date -u +%FT%TZ)" >> "$EV/$LABEL-01-clone.log"
fi
{
  echo "identity_utc=$(date -u +%FT%TZ) label=$LABEL admission=$ADMISSION"
  echo "clone_head=$(git -C "$REPO" rev-parse HEAD) expected=$CODE_HEAD"
  echo "clone_tree=$(git -C "$REPO" rev-parse 'HEAD^{tree}') expected=$CODE_TREE"
  echo "clone_status_tracked=[$(git -C "$REPO" status --porcelain --untracked-files=no | tr '\n' ';')]"
  echo "clone_status_all_count=$(git -C "$REPO" status --porcelain | wc -l)"
  echo "clone_remotes=[$(git -C "$REPO" remote | tr '\n' ';')]"
  echo "harness_sha256=$(h "$REPO/tools/music-analysis/research/engine_gpu_differential.py") expected=$HSHA"
  echo "engine_sha256=$(h "$REPO/pipelines/music-analysis/shared_pipeline/stage_major_engine.py")"
  echo "producer_sha256sums=$(h "$REPO/pipelines/music-analysis/SHA256SUMS") expected=$SUMS"
  echo "knowledge_overlay_sha256=$(h "$REPO/pipelines/music-analysis/knowledge-consumption-overlay.json") expected=$OVERLAY"
  echo "run_report_sha256=$(h "$RUN_REPORT") expected=$RSHA"
  echo "config_sha256=$(h "$CONFIG") expected=$CSHA"
  echo "fixture_manifest_sha256=$(h "$FIXTURES/manifest.json") expected=$FSHA"
  echo "synthetic-a.wav_sha256=$(h "$FIXTURES/synthetic-a.wav") expected=$WAV_A"
  echo "synthetic-b.wav_sha256=$(h "$FIXTURES/synthetic-b.wav") expected=$WAV_B"
  echo "profile_sha256=$(h "$PROFILE") expected=$PSHA"
  echo "model_receipt_demucs_whisper_sha256=$(h "$GPU_ROOT/model-receipt.json") expected=$R1"
  echo "model_receipt_omni_sha256=$(h "$OMNI_ROOT/omni-receipt.json") expected=$R2"
  echo "cpu_python=$CPU_PY version=$("$CPU_PY" -V 2>&1) sha256=$(h "$CPU_PY")"
  echo "python310_grammar_sweep=$(py310_sweep | tail -1)"
} > "$EV/$LABEL-01-identity.txt" 2>&1; cat "$EV/$LABEL-01-identity.txt"
[ "$(git -C "$REPO" rev-parse HEAD)" = "$CODE_HEAD" ] || abort "clone is not at CODE_HEAD"
[ "$(git -C "$REPO" rev-parse 'HEAD^{tree}')" = "$CODE_TREE" ] || abort "clone tree"
[ -z "$(git -C "$REPO" status --porcelain)" ] || abort "clone not clean"
[ -z "$(git -C "$REPO" remote)" ] || abort "clone still has a remote"
[ "$(h "$REPO/tools/music-analysis/research/engine_gpu_differential.py")" = "$HSHA" ] || abort "harness pin"
[ "$(h "$REPO/pipelines/music-analysis/SHA256SUMS")" = "$SUMS" ] || abort "producer SHA256SUMS pin"
[ "$(h "$REPO/pipelines/music-analysis/knowledge-consumption-overlay.json")" = "$OVERLAY" ] || abort "knowledge overlay pin"
[ "$(h "$RUN_REPORT")" = "$RSHA" ] || abort "run report pin"
[ "$(h "$CONFIG")" = "$CSHA" ] || abort "config pin"
[ "$(h "$FIXTURES/manifest.json")" = "$FSHA" ] || abort "fixture manifest pin"
[ "$(h "$FIXTURES/synthetic-a.wav")" = "$WAV_A" ] || abort "synthetic-a pin"
[ "$(h "$FIXTURES/synthetic-b.wav")" = "$WAV_B" ] || abort "synthetic-b pin"
[ "$(h "$PROFILE")" = "$PSHA" ] || abort "profile pin"
[ "$(h "$GPU_ROOT/model-receipt.json")" = "$R1" ] || abort "model receipt pin"
[ "$(h "$OMNI_ROOT/omni-receipt.json")" = "$R2" ] || abort "omni receipt pin"
grep -q 'not_parsed \[\]' "$EV/$LABEL-01-identity.txt" || abort "a module does not parse under the 3.10 grammar"
# 3 this run's own numba cache; the GPU must be visible to the workers
NUMBA=$D/numba-cache; mkdir -m 700 -p "$NUMBA"; export NUMBA_CACHE_DIR="$NUMBA"; unset CUDA_VISIBLE_DEVICES
OUT=$RUNS/$LABEL
echo "CHECKPOINT identity ok $(date -u +%FT%TZ)"
if [ "${PRECHECK_ONLY:-0}" = 1 ]; then   # rehearsal on the real host: the same host, idle, identity and lock code, no invocation
  cache_state precheck
  acquire; echo "PRECHECK acquire rc=$? (0 = all four held, then released)"; release
  idle_ok && echo "PRECHECK idle rule satisfied" || echo "PRECHECK NOT IDLE"
  ( cd "$REPO/tools/music-analysis/research" && "$CPU_PY" -B -c 'import sys;sys.path[:0]=[sys.argv[1],sys.argv[2]];import unified,language_profile as lp,acoustic;from knowledge_consumption import runtime as kr;from shared_pipeline import stage_major_engine as e;import engine_gpu_differential as g;print("import_ok",unified.__file__,acoustic.__file__,e.__file__,g.__file__);print("overlay_pin",kr.OVERLAY_SHA,"approved_reference_digests",len(kr.APPROVED_REFERENCE_DIGESTS))' "$REPO/pipelines/music-analysis" "$REPO/tools/music-analysis/research" ) 2>&1 | sed "s#$REPO#<clone>#g"
  echo "clone_status_all_count_after=$(git -C "$REPO" status --porcelain | wc -l)"
  check_only; echo "PRECHECK check_only rc=$?"
  echo "PRECHECK_ONLY done $(date -u +%FT%TZ)"; exit 0
fi
cache_state before-run
# 5 the locks, all-or-none, then three idle checks
acquire || abort "locks not all free: no dispatch"
for i in 1 2 3; do idle_core || { host_state; abort "host not idle after acquisition (reading $i): locks released with this exit, no dispatch"; }; sleep 1; done
host_state > "$EV/$LABEL-02-before.log" 2>&1; cat "$EV/$LABEL-02-before.log"
# 2 one invocation, its own session
HPID=
start_harness () {
  : > "$EV/$LABEL-run.log"
  setsid timeout 3600 "$CPU_PY" -B "$REPO/tools/music-analysis/research/engine_gpu_differential.py" \
    --run-report "$RUN_REPORT" --report-sha256 "$RSHA" --config "$CONFIG" --config-sha256 "$CSHA" \
    --fixtures "$FIXTURES" --out "$OUT" --producer "$REPO/pipelines/music-analysis" \
    --gpu-root "$GPU_ROOT" --omni-root "$OMNI_ROOT" --profile "$PROFILE" --profile-sha256 "$PSHA" > "$EV/$LABEL-run.log" 2>&1 &
  HPID=$!
  sleep 0.5
  echo "harness_pid=$HPID pgid=$(ps -o pgid= -p "$HPID" 2>/dev/null | tr -d ' ') sid=$(ps -o sid= -p "$HPID" 2>/dev/null | tr -d ' ') alive=$(kill -0 "$HPID" 2>/dev/null && echo yes || echo no) started=$(date -u +%FT%TZ) numba_cache_dir=$NUMBA_CACHE_DIR"
}
track_entries () { grep -o '"source_id"' "$OUT/report.json" 2>/dev/null | wc -l | tr -d ' '; }
between_tracks () {  # the harness group is frozen here: the guard snapshot between the two tracks (D.2, D.5)
  local rc
  echo "BETWEEN_TRACKS first track entry seen at $(date -u +%FT%TZ); harness group $HPID frozen ($(ps -o stat= -p "$HPID" 2>/dev/null))"
  sleep 0.3
  host_state > "$EV/$LABEL-03-between-tracks.log" 2>&1
  idle_core >> "$EV/$LABEL-03-between-tracks.log" 2>&1; rc=$?
  cat "$EV/$LABEL-03-between-tracks.log"
  if [ "$rc" = 0 ]; then
    kill -CONT -- "-$HPID" && echo "BETWEEN_TRACKS idle: harness resumed at $(date -u +%FT%TZ)"
  else
    echo "BETWEEN_TRACKS busy or unknown: the second track is not allowed to proceed; ending the run"
    kill -TERM -- "-$HPID"; sleep 3; kill -KILL -- "-$HPID" 2>/dev/null
    echo "BETWEEN_TRACKS_GUARD_FAILED $(date -u +%FT%TZ)"
  fi
  return $rc
}
check_only || abort "the entry's check-only pass did not end with exit 0 and no output directory"
GPU_SAMPLES=$EV/$LABEL-gpu-samples.log
gpu_sampler > "$GPU_SAMPLES" 2>&1 &
SAMPLER=$!
start_harness
PG=$(ps -o pgid= -p "$HPID" 2>/dev/null | tr -d ' ')
if [ "$PG" != "$HPID" ]; then   # the signals between tracks address the process group by the harness pid; anything else is not the shape this driver guards
  echo "UNEXPECTED process group: pgid=$PG harness_pid=$HPID; ending the run before any GPU use"
  kill -TERM -- "-$HPID" 2>/dev/null; kill -TERM "$HPID" 2>/dev/null; wait "$HPID" 2>/dev/null; abort "harness is not the leader of its own process group"
fi
# wait for the initial report (status RUNNING, no track entry yet) to be written and stable
for i in $(seq 1 7200); do
  kill -0 "$HPID" 2>/dev/null || break
  if [ -e "$OUT/report.json" ]; then s1=$(stat -c %s "$OUT/report.json"); sleep 0.5; s2=$(stat -c %s "$OUT/report.json"); [ "$s1" = "$s2" ] && break; fi
  sleep 0.5
done
echo "initial_report_size=$(stat -c %s "$OUT/report.json" 2>/dev/null) initial_report_entries=$(track_entries) at $(date -u +%FT%TZ)"
BT=none
while kill -0 "$HPID" 2>/dev/null; do
  if [ "$(track_entries)" -ge 1 ]; then
    kill -STOP -- "-$HPID"; BT=frozen
    if between_tracks; then BT=idle; else BT=guard_failed; fi
    break
  fi
  sleep 0.2
done
wait "$HPID"; RC=$?
kill "$SAMPLER" 2>/dev/null; wait "$SAMPLER" 2>/dev/null; SAMPLER=
echo "HARNESS_EXIT=$RC between_tracks=$BT $(date -u +%FT%TZ) gpu_samples=$(gpu_summary)"
[ "$BT" != guard_failed ] || { tail -c 1500 "$EV/$LABEL-run.log"; echo; host_state > "$EV/$LABEL-05-end.log" 2>&1; release; exit 3; }
tail -c 1500 "$EV/$LABEL-run.log"; echo
[ "$RC" = 0 ] || abort "harness did not end IDENTICAL (exit $RC); evidence kept, no retry"
[ "$(track_entries)" = 2 ] || abort "harness ended without two track entries"
thread_environment || abort "the harness report's thread environment is not the expected one"
# after the invocation: still held by this driver for the first snapshot
sleep 1
{ host_state; idle_core; } > "$EV/$LABEL-04-after-held.log" 2>&1; cat "$EV/$LABEL-04-after-held.log"
release
sleep 2
{ host_state; idle_core; } > "$EV/$LABEL-05-end.log" 2>&1; cat "$EV/$LABEL-05-end.log"
cache_state after-run
( cd "$OUT" && find . -type f ! -path '*/work-*' -printf '%s %p\n' | sort -k2 ) > "$EV/$LABEL-06-out-files.txt" 2>&1
echo "clone_status_all_count_after=$(git -C "$REPO" status --porcelain | wc -l)"
sha256sum "$OUT/report.json" "$OUT"/*/original.sqlite "$OUT"/*/served.sqlite 2>/dev/null
echo "CHECKPOINT done $(date -u +%FT%TZ)"
