# Read-only pre-check by the operator: the accepted eleven-content scope that
# stage_major_admitted_fetch.py reuses resolves on this host. Prints counts and
# byte totals only: no names, no paths, no hashes of any song, no audio byte.
set -u
R=/home/cc/audio-kg-full-two-r10
REPO=$R/operator/research-r27/repo
CPU_PY=/home/cc/audio-kg-mm-pilot-v1/manual-two.vpXAbJ/venv/bin/python
[ "$(git -C "$REPO" rev-parse HEAD)" = "6026e64e1e45a2108db87921ec8db644805e95b8" ] || { echo "ABORT clone head"; exit 2; }
cd "$REPO/tools/music-analysis/research" || exit 2
echo "utc=$(date -u +%FT%TZ) clone_head=$(git -C "$REPO" rev-parse HEAD) clone_dirty=$(git -C "$REPO" status --porcelain | wc -l)"
PYTHONPATH="$REPO/tools/music-analysis:$REPO/pipelines/music-analysis" "$CPU_PY" -B - <<'PYEOF'
import hashlib,json,pathlib
from datetime import datetime
from zoneinfo import ZoneInfo
from materialize_reference import select
root=pathlib.Path('/home/cc/audio-kg-full-two-r10');a=root/'operator/reference-authority-204'
scope_sha=hashlib.sha256((a/'scope.private.json').read_bytes()).hexdigest()
scope=json.loads((a/'scope.private.json').read_bytes())
rows,profile=select(root,scope)
print('scope',scope['scope'],'pins',len(scope['pins']),'scope_sha256',scope_sha)
print('contents',len(rows),'distinct_hashes',len({r['content_sha'] for r in rows}),'total_bytes',sum(r['size'] for r in rows),'max_bytes',max(r['size'] for r in rows))
print('one_remote',len({r['remote'] for r in rows})==1,'container_suffixes',sorted({r['path'].rsplit('.',1)[-1].lower() for r in rows}))
print('stat_fields',sorted(rows[0]['stat']),'row_fields',sorted(rows[0]))
print('profile_window',{k:profile[k] for k in ('timezone','start_hour','end_hour') if k in profile})
now=datetime.now(ZoneInfo(profile['timezone']));print('now_local',now.isoformat(timespec='seconds'),'window_open',profile['start_hour']<=now.hour<profile['end_hour'])
PYEOF
RC=$?; echo "SCOPE_PRECHECK_EXIT=$RC"; [ "$RC" = 0 ] || exit 2
echo "--- lock files present"; ls "$HOME/.cache/v100-shared-lease/lease.lock" "$HOME/.cache/mt-pruning/r23-admissions/pipeline.lock" "$HOME/.cache/mt-pruning/r23-admissions/batch.lock" "$R/manual-full.lock" 2>&1 | sed 's#.*/##'
echo "--- free"; free -g | sed -n 2p; df -h "$R" | tail -1
