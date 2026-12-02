"""Derive the driver of the harness's second run from the driver of its first
run. Every anchor must occur exactly once; the script stops otherwise.
  usage: python patch-h2.py <first-run driver> <second-run driver>
"""
import sys,pathlib
src,dst=sys.argv[1:3]
s=pathlib.Path(src).read_text(encoding='utf-8')
def rep(old,new):
    global s
    assert s.count(old)==1,('anchor count',s.count(old),old[:70])
    s=s.replace(old,new)
rep("""# The harness's first run on V100: engine_gpu_differential.py at DELTA_HEAD
# over the two sealed <=120 s synthetic tracks of e2e-r23-3, under the nine
# mandatory conditions of kaicreator-mm/audio-kg#227 (D.1-D.9). Not to be
# started before the #228 review has ended and while no other batch holds the
# four public locks (D.5).""",
"""# The harness's second run on V100: engine_gpu_differential.py at CODE_HEAD,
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
#   - the harness report's thread environment is checked after the run""")
rep("#   usage (on the host): bash <this file> \"<#227 verdict comment url>\" <label>","#   usage (on the host): bash <this file> \"<admission comment url>\" <label>")
rep("#   1 exact identity: a fresh clone of DELTA_HEAD from a bundle in its own","#   1 exact identity: the clone at CODE_HEAD in its own directory (created from")
rep("#     directory (no network, no fetch, no download, no install; the clone has","#     a bundle, advanced from bundles; no network, no fetch, no download, no")
rep("#     no remote afterwards); HEAD, tree and clean status recorded; every pin","#     install; the clone has no remote); HEAD, tree and clean status recorded;")
rep("#     re-hashed from real bytes before the run\n#   2 shape","#     every pin re-hashed from real bytes before the run\n#   2 shape")
rep("CODE_HEAD=162602c75744b99874f47d002b88c2abc3ad1456; CODE_TREE=17052eed81c6bf9bc9b17c4a41d4fab284f350ed","CODE_HEAD=502697ceaacca1f463d88851fb0c223f2021b801; CODE_TREE=16b3b63da624592d6c07867f049e55372e99032c")
rep("BUNDLE=$D/incoming/akg-r25-harness.bundle; BUNDLE_SHA=1d3c9bde0bd551b67129977703f6f5c5533aded46a0ddaaf7cabfc849d2a952f","BUNDLE=$D/incoming/akg-r25-harness-3.bundle; BUNDLE_SHA=23c4a28990b727163ff1f2f162199b93f4e0fa01211ab2a40fd1ee5ff6c7ade4   # only if the clone directory did not exist")
rep("HSHA=1eb32b3f69a48108ff97130bfc73bc1b0e855a8fe2ffb5d37716368ba7bedc21   # the harness module, the DELTA_HEAD blob (LF)","HSHA=7b0e65947c155b1febf8744656ae13eb7ad68074a884e469b777c81536e2fae4   # the harness module, the CODE_HEAD blob (LF)")
rep("""  echo "ABORT: $* ($(date -u +%FT%TZ))"
  [ "${#FD[@]}" -gt 0 ] && release""","""  echo "ABORT: $* ($(date -u +%FT%TZ))"
  [ -n "${SAMPLER:-}" ] && kill "$SAMPLER" 2>/dev/null
  [ "${#FD[@]}" -gt 0 ] && release""")
FUNCS=r'''check_only () {  # the entry itself before its first track, GPU hidden: identity, thread binding, pool check, run read-back, plan; no output directory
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
'''
anchor='mkdir -m 700 -p "$D" 2>/dev/null || true; chmod 700 "$D";'
rep(anchor,FUNCS+anchor)
rep("""  echo "clone_status_all_count_after=$(git -C "$REPO" status --porcelain | wc -l)"
  echo "PRECHECK_ONLY done $(date -u +%FT%TZ)"; exit 0""","""  echo "clone_status_all_count_after=$(git -C "$REPO" status --porcelain | wc -l)"
  check_only; echo "PRECHECK check_only rc=$?"
  echo "PRECHECK_ONLY done $(date -u +%FT%TZ)"; exit 0""")
rep("# 1 exact identity: the fresh clone of DELTA_HEAD from the bundle","# 1 exact identity: the clone at CODE_HEAD (created from a bundle the first time, advanced from bundles since; no remote)")
rep("""start_harness
PG=$(ps -o pgid= -p "$HPID" 2>/dev/null | tr -d ' ')""","""check_only || abort "the entry's check-only pass did not end with exit 0 and no output directory"
GPU_SAMPLES=$EV/$LABEL-gpu-samples.log
gpu_sampler > "$GPU_SAMPLES" 2>&1 &
SAMPLER=$!
start_harness
PG=$(ps -o pgid= -p "$HPID" 2>/dev/null | tr -d ' ')""")
rep("""wait "$HPID"; RC=$?
echo "HARNESS_EXIT=$RC between_tracks=$BT $(date -u +%FT%TZ)\"""","""wait "$HPID"; RC=$?
kill "$SAMPLER" 2>/dev/null; wait "$SAMPLER" 2>/dev/null; SAMPLER=
echo "HARNESS_EXIT=$RC between_tracks=$BT $(date -u +%FT%TZ) gpu_samples=$(gpu_summary)\"""")
rep("""[ "$(track_entries)" = 2 ] || abort "harness ended without two track entries\"""","""[ "$(track_entries)" = 2 ] || abort "harness ended without two track entries"
thread_environment || abort "the harness report's thread environment is not the expected one\"""")
s=s.replace('DELTA_HEAD','CODE_HEAD')
assert 'DELTA_HEAD' not in s,'DELTA_HEAD left'
assert s.count('check_only () {')==1
pathlib.Path(dst).write_text(s,encoding='utf-8',newline='\n')
print('written',dst,len(s),'bytes')
