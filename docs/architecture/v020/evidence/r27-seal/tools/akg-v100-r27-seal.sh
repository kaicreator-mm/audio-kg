#!/usr/bin/env bash
# R27 seal on V100: the full test suites under the qualified interpreters,
# then the long-360 config and plan sealed from real bytes at the exact commit,
# then the CPU-side validation (CPU phases on 152 s and 360 s synthetic inputs,
# GPU phases as stand-ins) under that contract. CPU only; no GPU; no model
# load; no real song. The long fixtures are the ones the r25 seal generated
# (the fixture generator is unchanged), verified again here.
# The four public locks are held read-only, non-blocking, around the tests and
# the config build only; cpu-validate runs afterwards WITHOUT outer locks
# because the entry takes the same locks itself.
# Sealing is not an admission.
#   usage: akg-v100-r27-seal.sh <code head> <code tree>      env: CONTRACT, SUFFIX
set -ux
HEAD_SHA="${1:?code head}"; TREE_SHA="${2:?code tree}"
R27=/home/cc/audio-kg-full-two-r10/operator/research-r27
FIX=/home/cc/audio-kg-full-two-r10/operator/research-r25/fixtures-long-2
CPU_PY=/home/cc/audio-kg-mm-pilot-v1/manual-two.vpXAbJ/venv/bin/python
LEASE=$HOME/.cache/v100-shared-lease;MT=$HOME/.cache/mt-pruning/r23-admissions
C="${CONTRACT:-contract-long}"; S="${SUFFIX:-long}"
umask 077
abort () { echo "ABORT: $* ($(date -u +%FT%TZ))"; exit 2; }
release () { exec 9>&- 10>&- 11>&- 12>&- 2>/dev/null; echo "LOCKS_RELEASED $(date -u +%FT%TZ)"; }
[ -e "$R27/$C" ] && abort "$C exists; a seal is never overwritten"
[ -e "$R27/cpu-only-validation-$S" ] && abort "validation dir $S exists"
[ -d "$FIX" ] || abort "long fixtures missing"
mkdir -m 700 -p "$R27/scratch"
exec 9<"$LEASE/lease.lock" || exit 75
exec 10<"$MT/pipeline.lock" || { exec 9>&-; exit 75; }
exec 11<"$MT/batch.lock" || { exec 9>&- 10>&-; exit 75; }
exec 12</home/cc/audio-kg-full-two-r10/manual-full.lock || { exec 9>&- 10>&- 11>&-; exit 75; }
flock -n 9 || { echo "LEASE_BUSY shared"; exit 75; }
flock -n 10 || { echo "LEASE_BUSY mt_pipeline"; exit 75; }
flock -n 11 || { echo "LEASE_BUSY mt_batch"; exit 75; }
flock -n 12 || { echo "LEASE_BUSY akg_manual"; exit 75; }
echo "LOCKS_HELD $(date -u +%FT%TZ)"
[ "$(git -C "$R27/repo" rev-parse HEAD)" = "$HEAD_SHA" ] && [ "$(git -C "$R27/repo" rev-parse 'HEAD^{tree}')" = "$TREE_SHA" ] || { release; abort identity; }
[ -z "$(git -C "$R27/repo" status --porcelain)" ] || { release; abort "clone not clean"; }
export CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1 NUMBA_CACHE_DIR="$R27/scratch/numba-cache"
cd "$R27/repo/tools/music-analysis/research" || { release; abort cd; }
PYTHONPATH="$R27/repo/tools/music-analysis:$R27/repo/pipelines/music-analysis" timeout 1500 "$CPU_PY" -B -m unittest discover -s . -p 'test_*.py' > "$R27/tests-research-$S.log" 2>&1 || { tail -20 "$R27/tests-research-$S.log"; release; abort "research tests"; }
echo "RESEARCH_TESTS_EXIT=0"; tail -3 "$R27/tests-research-$S.log"
cd "$R27/repo/pipelines/music-analysis" || { release; abort cd; }
timeout 1800 "$CPU_PY" -B -m unittest -v test_stage_major_engine > "$R27/tests-engine-$S.log" 2>&1 || { tail -20 "$R27/tests-engine-$S.log"; release; abort "engine tests"; }
echo "ENGINE_TESTS_EXIT=0"; tail -3 "$R27/tests-engine-$S.log"
timeout 1800 "$CPU_PY" -B -m unittest discover -s . -p 'test_*.py' > "$R27/tests-pipeline-$S.log" 2>&1 || { tail -20 "$R27/tests-pipeline-$S.log"; release; abort "pipeline tests"; }
echo "PIPELINE_TESTS_EXIT=0"; tail -3 "$R27/tests-pipeline-$S.log"
cd "$R27/repo/tools/music-analysis/research" || { release; abort cd; }
"$CPU_PY" -B stage_major_fixtures.py verify --root "$FIX" > "$R27/fixtures-long-verify-$S.json" 2>&1 || { release; abort "long fixture verify"; }
echo "FIXTURES_LONG_VERIFY_EXIT=0"
LM=$(sha256sum "$FIX/manifest.json" | cut -c1-64); echo "long manifest on host: $LM in repo: $(sha256sum stage-major-fixture-manifest-long.json | cut -c1-64)"; [ "$LM" = "$(sha256sum stage-major-fixture-manifest-long.json | cut -c1-64)" ] || { release; abort "long manifest differs from the repository copy"; }
mkdir -m 700 "$R27/$C"
"$CPU_PY" -B stage_major_config.py build --spec stage-major-spec-long-r27.json --expect-head "$HEAD_SHA" --expect-tree "$TREE_SHA" --out "$R27/$C/config.json" > "$R27/$C/build.json" 2>&1 || { tail -c 600 "$R27/$C/build.json"; release; abort "config build"; }
CSHA=$(sha256sum "$R27/$C/config.json" | cut -d' ' -f1); echo "CONFIG_LONG_SHA=$CSHA"
"$CPU_PY" -B stage_major_config.py plan --config "$R27/$C/config.json" --config-sha "$CSHA" --manifest "$FIX/manifest.json" --out "$R27/$C/plan.json" > "$R27/$C/plan-build.json" 2>&1 || { tail -c 600 "$R27/$C/plan-build.json"; release; abort "plan build"; }
PSHA=$(sha256sum "$R27/$C/plan.json" | cut -d' ' -f1); echo "PLAN_LONG_SHA=$PSHA"
echo "CHECKPOINT sealed $(date -u +%FT%TZ)"
release
# The entry takes the four locks itself here.
timeout 2400 "$CPU_PY" -B stage_major_run.py cpu-validate --config "$R27/$C/config.json" --config-sha "$CSHA" --plan "$R27/$C/plan.json" --plan-sha "$PSHA" --fixtures "$FIX" --out "$R27/cpu-only-validation-$S" --scratch "$R27/scratch" > "$R27/cpu-only-validation-$S.log" 2>&1
RC=$?; echo "CPU_VALIDATE_LONG_EXIT=$RC"; tail -c 600 "$R27/cpu-only-validation-$S.log"; echo
[ "$RC" = 0 ] || abort "cpu-only validation under the long plan"
echo "report_long_sha=$(sha256sum "$R27/cpu-only-validation-$S/report.json" | cut -c1-64) guards_long_sha=$(sha256sum "$R27/cpu-only-validation-$S/guards.jsonl" | cut -c1-64)"
echo "tracked modifications: $(git -C "$R27/repo" status --porcelain --untracked-files=no | wc -l) untracked: $(git -C "$R27/repo" status --porcelain | wc -l)"
echo "gpu=$(nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader | tr -d ' ') akg_units=$(systemctl --user list-units --type=service --all --no-legend --plain 2>/dev/null | grep -c 'akg-integrated')"
echo "CHECKPOINT done $(date -u +%FT%TZ)"
