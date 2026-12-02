#!/usr/bin/env bash
# R25 seal on V100 for the whole-song qualification run: config and plan under
# the long-360 profile, sealed from real bytes at the exact commit, then the
# CPU-side validation (CPU phases on 152 s and 360 s inputs, GPU phases as
# stand-ins) under that contract. CPU only; no GPU; no model load.
# The four public locks are held read-only, non-blocking, around the tests and
# the config build only; cpu-validate runs afterwards WITHOUT outer locks
# because the entry takes the same locks itself.
# Sealing is not an admission.
# Usage: akg-v100-r25-seal.sh <code head> <code tree>
set -ux
HEAD_SHA="${1:?code head}"; TREE_SHA="${2:?code tree}"
R25=/home/cc/audio-kg-full-two-r10/operator/research-r25
CPU_PY=/home/cc/audio-kg-mm-pilot-v1/manual-two.vpXAbJ/venv/bin/python
LEASE=$HOME/.cache/v100-shared-lease;MT=$HOME/.cache/mt-pruning/r23-admissions
umask 077
abort () { echo "ABORT: $* ($(date -u +%FT%TZ))"; exit 2; }
release () { exec 9>&- 10>&- 11>&- 12>&- 2>/dev/null; echo "LOCKS_RELEASED $(date -u +%FT%TZ)"; }
[ -e "$R25/${CONTRACT:-contract-long}" ] && abort "contract-long exists; a seal is never overwritten"
[ -e "$R25/cpu-only-validation-${SUFFIX:-long}" ] && abort "validation-long dir exists"
exec 9<"$LEASE/lease.lock" || exit 75
exec 10<"$MT/pipeline.lock" || { exec 9>&-; exit 75; }
exec 11<"$MT/batch.lock" || { exec 9>&- 10>&-; exit 75; }
exec 12</home/cc/audio-kg-full-two-r10/manual-full.lock || { exec 9>&- 10>&- 11>&-; exit 75; }
flock -n 9 || { echo "LEASE_BUSY shared"; exit 75; }
flock -n 10 || { echo "LEASE_BUSY mt_pipeline"; exit 75; }
flock -n 11 || { echo "LEASE_BUSY mt_batch"; exit 75; }
flock -n 12 || { echo "LEASE_BUSY akg_manual"; exit 75; }
echo "LOCKS_HELD $(date -u +%FT%TZ)"
git -C "$R25/repo" fetch -q origin 2>/dev/null || echo "note: github fetch skipped; object arrives by bundle"
git -C "$R25/repo" checkout -q --detach "$HEAD_SHA" || abort checkout
[ "$(git -C "$R25/repo" rev-parse HEAD)" = "$HEAD_SHA" ] && [ "$(git -C "$R25/repo" rev-parse 'HEAD^{tree}')" = "$TREE_SHA" ] || abort identity
[ -z "$(git -C "$R25/repo" status --porcelain)" ] || abort "clone not clean"
echo "executable diff since the last V100-tested head 7186fe32e30e367e2266a652975abb3e17ae0f69:"; git -C "$R25/repo" diff --stat 7186fe32e30e367e2266a652975abb3e17ae0f69 HEAD -- '*.py' '*.json' | tail -6; echo "(end)"
export CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1 NUMBA_CACHE_DIR="$R25/scratch/numba-cache"
cd "$R25/repo/tools/music-analysis/research" || abort cd
PYTHONPATH="$R25/repo/tools/music-analysis:$R25/repo/pipelines/music-analysis" timeout 1500 "$CPU_PY" -B -m unittest discover -s . -p 'test_*.py' > "$R25/tests-research-seal.log" 2>&1 || { tail -20 "$R25/tests-research-seal.log"; release; abort "research tests"; }
echo "RESEARCH_TESTS_EXIT=0"; tail -3 "$R25/tests-research-seal.log"
cd "$R25/repo/pipelines/music-analysis" || abort cd
timeout 1800 "$CPU_PY" -B -m unittest -v test_stage_major_engine > "$R25/tests-engine-seal.log" 2>&1 || { tail -20 "$R25/tests-engine-seal.log"; release; abort "engine tests"; }
echo "ENGINE_TESTS_EXIT=0"; tail -3 "$R25/tests-engine-seal.log"
timeout 1800 "$CPU_PY" -B -m unittest discover -s . -p 'test_*.py' > "$R25/tests-pipeline-seal.log" 2>&1 || { tail -20 "$R25/tests-pipeline-seal.log"; release; abort "pipeline tests"; }
echo "PIPELINE_TESTS_EXIT=0"; tail -3 "$R25/tests-pipeline-seal.log"
cd "$R25/repo/tools/music-analysis/research" || abort cd
# long fixtures: generated once by this generator, then only verified
if [ ! -e "$R25/fixtures-long-2" ]; then "$CPU_PY" -B stage_major_fixtures.py generate --root "$R25/fixtures-long-2" --layout long > "$R25/fixtures-long-2-generate.json" 2>&1 || { release; abort "long fixture generate"; }; fi
"$CPU_PY" -B stage_major_fixtures.py verify --root "$R25/fixtures-long-2" > "$R25/fixtures-long-2-verify.json" 2>&1 || { release; abort "long fixture verify"; }
echo "FIXTURES_LONG_VERIFY_EXIT=0"
LM=$(sha256sum "$R25/fixtures-long-2/manifest.json" | cut -c1-64); echo "long manifest on host: $LM in repo: $(sha256sum stage-major-fixture-manifest-long.json | cut -c1-64)"; [ "$LM" = "$(sha256sum stage-major-fixture-manifest-long.json | cut -c1-64)" ] || { release; abort "long manifest differs from the repository copy"; }
mkdir -m 700 "$R25/${CONTRACT:-contract-long}"
"$CPU_PY" -B stage_major_config.py build --spec stage-major-spec-long.json --expect-head "$HEAD_SHA" --expect-tree "$TREE_SHA" --out "$R25/${CONTRACT:-contract-long}/config.json" > "$R25/${CONTRACT:-contract-long}/build.json" 2>&1 || { tail -c 600 "$R25/${CONTRACT:-contract-long}/build.json"; release; abort "config build"; }
CSHA=$(sha256sum "$R25/${CONTRACT:-contract-long}/config.json" | cut -d' ' -f1); echo "CONFIG_LONG_SHA=$CSHA"
"$CPU_PY" -B stage_major_config.py plan --config "$R25/${CONTRACT:-contract-long}/config.json" --config-sha "$CSHA" --manifest "$R25/fixtures-long-2/manifest.json" --out "$R25/${CONTRACT:-contract-long}/plan.json" > "$R25/${CONTRACT:-contract-long}/plan-build.json" 2>&1 || { tail -c 600 "$R25/${CONTRACT:-contract-long}/plan-build.json"; release; abort "plan build"; }
PSHA=$(sha256sum "$R25/${CONTRACT:-contract-long}/plan.json" | cut -d' ' -f1); echo "PLAN_LONG_SHA=$PSHA"
echo "CHECKPOINT sealed $(date -u +%FT%TZ)"
release
# The entry takes the four locks itself here.
timeout 2400 "$CPU_PY" -B stage_major_run.py cpu-validate --config "$R25/${CONTRACT:-contract-long}/config.json" --config-sha "$CSHA" --plan "$R25/${CONTRACT:-contract-long}/plan.json" --plan-sha "$PSHA" --fixtures "$R25/fixtures-long-2" --out "$R25/cpu-only-validation-${SUFFIX:-long}" --scratch "$R25/scratch" > "$R25/cpu-only-validation-${SUFFIX:-long}.log" 2>&1
RC=$?; echo "CPU_VALIDATE_LONG_EXIT=$RC"; tail -c 600 "$R25/cpu-only-validation-${SUFFIX:-long}.log"; echo
[ "$RC" = 0 ] || abort "cpu-only validation under the long plan"
echo "report_long_sha=$(sha256sum "$R25/cpu-only-validation-${SUFFIX:-long}/report.json" | cut -c1-64) guards_long_sha=$(sha256sum "$R25/cpu-only-validation-${SUFFIX:-long}/guards.jsonl" | cut -c1-64)"
echo "tracked modifications: $(git -C "$R25/repo" status --porcelain --untracked-files=no | wc -l) untracked: $(git -C "$R25/repo" status --porcelain | wc -l)"
echo "gpu=$(nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader | tr -d ' ') akg_units=$(systemctl --user list-units --type=service --all --no-legend --plain 2>/dev/null | grep -c 'akg-integrated')"
echo "CHECKPOINT done $(date -u +%FT%TZ)"
