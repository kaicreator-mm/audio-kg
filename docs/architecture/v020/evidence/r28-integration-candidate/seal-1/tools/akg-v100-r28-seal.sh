#!/usr/bin/env bash
# R28 seal on V100 (the integration candidate: the R25 and R27 lines merged):
# the full test suites under the qualified interpreters, the <=120 s fixtures
# regenerated with this head's generator, the long fixtures verified again,
# then two contracts sealed from real bytes at the exact commit — long-360
# and standard-120 — and the CPU-side validation under each (CPU phases on the
# synthetic inputs, GPU phases as stand-ins). CPU only; no GPU; no model load;
# no real song. The four public locks are held read-only, non-blocking, around
# the tests and the config builds only; cpu-validate runs afterwards WITHOUT
# outer locks because the entry takes the same locks itself.
# Sealing is not an admission.
#   usage: akg-v100-r28-seal.sh <code head> <code tree>
set -ux
HEAD_SHA="${1:?code head}"; TREE_SHA="${2:?code tree}"
R=/home/cc/audio-kg-full-two-r10/operator/research-r28
FIXLONG=/home/cc/audio-kg-full-two-r10/operator/research-r25/fixtures-long-2
FIX120=$R/fixtures-120
CPU_PY=/home/cc/audio-kg-mm-pilot-v1/manual-two.vpXAbJ/venv/bin/python
LEASE=$HOME/.cache/v100-shared-lease;MT=$HOME/.cache/mt-pruning/r23-admissions
umask 077
abort () { echo "ABORT: $* ($(date -u +%FT%TZ))"; exit 2; }
release () { exec 9>&- 10>&- 11>&- 12>&- 2>/dev/null; echo "LOCKS_RELEASED $(date -u +%FT%TZ)"; }
for d in contract-long contract-120 cpu-only-validation-long cpu-only-validation-120 fixtures-120; do [ -e "$R/$d" ] && abort "$d exists; a seal is never overwritten"; done
[ -d "$FIXLONG" ] || abort "long fixtures missing"
mkdir -m 700 -p "$R/scratch"
exec 9<"$LEASE/lease.lock" || exit 75
exec 10<"$MT/pipeline.lock" || { exec 9>&-; exit 75; }
exec 11<"$MT/batch.lock" || { exec 9>&- 10>&-; exit 75; }
exec 12</home/cc/audio-kg-full-two-r10/manual-full.lock || { exec 9>&- 10>&- 11>&-; exit 75; }
flock -n 9 || { echo "LEASE_BUSY shared"; exit 75; }
flock -n 10 || { echo "LEASE_BUSY mt_pipeline"; exit 75; }
flock -n 11 || { echo "LEASE_BUSY mt_batch"; exit 75; }
flock -n 12 || { echo "LEASE_BUSY akg_manual"; exit 75; }
echo "LOCKS_HELD $(date -u +%FT%TZ)"
[ "$(git -C "$R/repo" rev-parse HEAD)" = "$HEAD_SHA" ] && [ "$(git -C "$R/repo" rev-parse 'HEAD^{tree}')" = "$TREE_SHA" ] || { release; abort identity; }
[ -z "$(git -C "$R/repo" status --porcelain)" ] && [ -z "$(git -C "$R/repo" remote)" ] || { release; abort "clone not clean or has a remote"; }
export CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1 NUMBA_CACHE_DIR="$R/scratch/numba-cache"
cd "$R/repo/tools/music-analysis/research" || { release; abort cd; }
PYTHONPATH="$R/repo/tools/music-analysis:$R/repo/pipelines/music-analysis" timeout 1500 "$CPU_PY" -B -m unittest discover -s . -p 'test_*.py' > "$R/tests-research-integration.log" 2>&1 || { tail -20 "$R/tests-research-integration.log"; release; abort "research tests"; }
echo "RESEARCH_TESTS_EXIT=0"; tail -3 "$R/tests-research-integration.log"
cd "$R/repo/pipelines/music-analysis" || { release; abort cd; }
timeout 1800 "$CPU_PY" -B -m unittest -v test_stage_major_engine > "$R/tests-engine-integration.log" 2>&1 || { tail -20 "$R/tests-engine-integration.log"; release; abort "engine tests"; }
echo "ENGINE_TESTS_EXIT=0"; tail -3 "$R/tests-engine-integration.log"
timeout 1800 "$CPU_PY" -B -m unittest discover -s . -p 'test_*.py' > "$R/tests-pipeline-integration.log" 2>&1 || { tail -20 "$R/tests-pipeline-integration.log"; release; abort "pipeline tests"; }
echo "PIPELINE_TESTS_EXIT=0"; tail -3 "$R/tests-pipeline-integration.log"
cd "$R/repo/tools/music-analysis/research" || { release; abort cd; }
"$CPU_PY" -B stage_major_fixtures.py generate --root "$FIX120" > "$R/fixtures-120-generate.json" 2>&1 || { tail -c 600 "$R/fixtures-120-generate.json"; release; abort "fixture generation"; }
"$CPU_PY" -B stage_major_fixtures.py verify --root "$FIX120" > "$R/fixtures-120-verify.json" 2>&1 || { tail -c 600 "$R/fixtures-120-verify.json"; release; abort "120 fixture verify"; }
echo "FIXTURES_120_EXIT=0"; cat "$R/fixtures-120-verify.json" | cut -c1-400; echo
"$CPU_PY" -B stage_major_fixtures.py verify --root "$FIXLONG" > "$R/fixtures-long-verify-integration.json" 2>&1 || { tail -c 600 "$R/fixtures-long-verify-integration.json"; release; abort "long fixture verify"; }
echo "FIXTURES_LONG_VERIFY_EXIT=0"; cat "$R/fixtures-long-verify-integration.json" | cut -c1-400; echo
LM=$(sha256sum "$FIXLONG/manifest.json" | cut -c1-64); echo "long manifest on host: $LM in repo: $(sha256sum stage-major-fixture-manifest-long.json | cut -c1-64)"; [ "$LM" = "$(sha256sum stage-major-fixture-manifest-long.json | cut -c1-64)" ] || { release; abort "long manifest differs from the repository copy"; }
seal () {  # <contract dir> <suffix> <spec> <fixtures dir>; sets CSHA_<suffix> and PSHA_<suffix>
  local c="$1" spec="$3" fix="$4"
  local -n cref="CSHA_$2" pref="PSHA_$2"
  mkdir -m 700 "$R/$c"
  "$CPU_PY" -B stage_major_config.py build --spec "$spec" --expect-head "$HEAD_SHA" --expect-tree "$TREE_SHA" --out "$R/$c/config.json" > "$R/$c/build.json" 2>&1 || { tail -c 600 "$R/$c/build.json"; release; abort "config build $c"; }
  cref=$(sha256sum "$R/$c/config.json" | cut -d' ' -f1); echo "CONFIG_${c}_SHA=$cref"
  "$CPU_PY" -B stage_major_config.py plan --config "$R/$c/config.json" --config-sha "$cref" --manifest "$fix/manifest.json" --out "$R/$c/plan.json" > "$R/$c/plan-build.json" 2>&1 || { tail -c 600 "$R/$c/plan-build.json"; release; abort "plan build $c"; }
  pref=$(sha256sum "$R/$c/plan.json" | cut -d' ' -f1); echo "PLAN_${c}_SHA=$pref"
}
seal contract-long long stage-major-spec-long-r28.json "$FIXLONG"
seal contract-120 120 stage-major-spec-r28.json "$FIX120"
echo "CHECKPOINT sealed $(date -u +%FT%TZ)"
release
# The entry takes the four locks itself here.
timeout 2400 "$CPU_PY" -B stage_major_run.py cpu-validate --config "$R/contract-long/config.json" --config-sha "$CSHA_long" --plan "$R/contract-long/plan.json" --plan-sha "$PSHA_long" --fixtures "$FIXLONG" --out "$R/cpu-only-validation-long" --scratch "$R/scratch" > "$R/cpu-only-validation-long.log" 2>&1
RC=$?; echo "CPU_VALIDATE_LONG_EXIT=$RC"; tail -c 600 "$R/cpu-only-validation-long.log"; echo
[ "$RC" = 0 ] || abort "cpu-only validation under the long plan"
timeout 2400 "$CPU_PY" -B stage_major_run.py cpu-validate --config "$R/contract-120/config.json" --config-sha "$CSHA_120" --plan "$R/contract-120/plan.json" --plan-sha "$PSHA_120" --fixtures "$FIX120" --out "$R/cpu-only-validation-120" --scratch "$R/scratch" > "$R/cpu-only-validation-120.log" 2>&1
RC=$?; echo "CPU_VALIDATE_120_EXIT=$RC"; tail -c 600 "$R/cpu-only-validation-120.log"; echo
[ "$RC" = 0 ] || abort "cpu-only validation under the standard plan"
for s in long 120; do echo "report_$s sha=$(sha256sum "$R/cpu-only-validation-$s/report.json" | cut -c1-64) guards_$s sha=$(sha256sum "$R/cpu-only-validation-$s/guards.jsonl" | cut -c1-64)"; done
echo "tracked modifications: $(git -C "$R/repo" status --porcelain --untracked-files=no | wc -l) untracked: $(git -C "$R/repo" status --porcelain | wc -l)"
echo "gpu=$(nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader | tr -d ' ') akg_units=$(systemctl --user list-units --type=service --all --no-legend --plain 2>/dev/null | grep -c 'akg-integrated')"
echo "CHECKPOINT done $(date -u +%FT%TZ)"
