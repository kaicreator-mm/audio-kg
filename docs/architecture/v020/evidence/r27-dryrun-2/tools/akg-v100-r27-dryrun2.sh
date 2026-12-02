#!/usr/bin/env bash
# Second dry run of the admitted-content path on SYNTHETIC sources, CPU only,
# in a second directory, at the head that fixes the entry: the first
# real-song sequence (2026-12-02T19:47Z) stopped inside the entry's sealed(),
# which the first dry run had exercised only at an earlier head. Same steps
# as the first dry run, plus the entry's refusal of an operator pin that is
# not the receipt's hash.
# Dry run of the admitted-content path on SYNTHETIC sources, CPU only.
# Two synthetic tone tracks of the sealed layout are encoded to MP3 with the
# pinned FFmpeg and placed in a private "admitted" source root; a fixture
# receipt (issue 1, comment 0: a syntactic fixture, never an admission) binds
# them to the fixed code and to a config sealed at that commit; an admitted
# plan is built; and the CPU-side validation runs both arms' CPU phases on the
# MP3 sources (GPU outputs as stand-ins, no completion row). No real song, no
# GPU, no model load. Nothing here is an admission or a measurement.
# Runs in its own directory so that the reviewed r27 area stays untouched.
#   usage: akg-v100-r27-dryrun.sh <fix head> <fix tree> <bundle name> <bundle sha256>
set -ux
HEAD_SHA="${1:?fix head}"; TREE_SHA="${2:?fix tree}"; BUNDLE="${3:?bundle name}"; BSHA="${4:?bundle sha256}"
D=/home/cc/audio-kg-full-two-r10/operator/research-r27-dryrun-2
SRC=/home/cc/audio-kg-full-two-r10/operator/research-r27
CPU_PY=/home/cc/audio-kg-mm-pilot-v1/manual-two.vpXAbJ/venv/bin/python
LEASE=$HOME/.cache/v100-shared-lease;MT=$HOME/.cache/mt-pruning/r23-admissions
umask 077
abort () { echo "ABORT: $* ($(date -u +%FT%TZ))"; exit 2; }
release () { exec 9>&- 10>&- 11>&- 12>&- 2>/dev/null; echo "LOCKS_RELEASED $(date -u +%FT%TZ)"; }
mkdir -m 700 -p "$D/incoming" && chmod 700 "$D"
[ -e "$D/contract" ] && abort "a dry run is never overwritten"
[ "$(sha256sum "$D/incoming/$BUNDLE" | cut -c1-64)" = "$BSHA" ] || abort "bundle sha differs"
if [ ! -d "$D/repo" ]; then git clone -q "$SRC/repo" "$D/repo" || abort "local clone"; fi
[ -z "$(git -C "$D/repo" status --porcelain)" ] || abort "clone not clean before the fetch"
( cd "$D/incoming" && git -C "$D/repo" fetch -q "$PWD/$BUNDLE" HEAD ) || abort "bundle fetch"
git -C "$D/repo" checkout -q --detach "$HEAD_SHA" || abort checkout
[ "$(git -C "$D/repo" rev-parse HEAD)" = "$HEAD_SHA" ] && [ "$(git -C "$D/repo" rev-parse 'HEAD^{tree}')" = "$TREE_SHA" ] || abort identity
[ -z "$(git -C "$D/repo" status --porcelain)" ] || abort "clone not clean"
echo "identity ok: head=$HEAD_SHA tree=$TREE_SHA"
exec 9<"$LEASE/lease.lock" || exit 75
exec 10<"$MT/pipeline.lock" || { exec 9>&-; exit 75; }
exec 11<"$MT/batch.lock" || { exec 9>&- 10>&-; exit 75; }
exec 12</home/cc/audio-kg-full-two-r10/manual-full.lock || { exec 9>&- 10>&- 11>&-; exit 75; }
flock -n 9 || { echo "LEASE_BUSY shared"; exit 75; }
flock -n 10 || { echo "LEASE_BUSY mt_pipeline"; exit 75; }
flock -n 11 || { echo "LEASE_BUSY mt_batch"; exit 75; }
flock -n 12 || { echo "LEASE_BUSY akg_manual"; exit 75; }
echo "LOCKS_HELD $(date -u +%FT%TZ)"
export CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1 NUMBA_CACHE_DIR="$D/scratch/numba-cache"
mkdir -m 700 -p "$D/scratch"
cd "$D/repo/tools/music-analysis/research" || { release; abort cd; }
"$CPU_PY" -B - "$D" "$HEAD_SHA" "$TREE_SHA" > "$D/spec-and-sources.json" 2>&1 <<'PYEOF' || { tail -c 800 "$D/spec-and-sources.json"; release; abort "spec, sources, receipt"; }
import hashlib,json,pathlib,subprocess,sys
D=pathlib.Path(sys.argv[1]);head,tree=sys.argv[2],sys.argv[3];R=D/'repo/tools/music-analysis/research'
spec=json.loads((R/'stage-major-spec-long-r27.json').read_text());spec['candidate']=str(D/'repo/pipelines/music-analysis');assert spec['candidate']!=json.loads((R/'stage-major-spec-long-r27.json').read_text())['candidate']
(D/'spec.json').write_text(json.dumps(spec,indent=2)+'\n')
src=D/'src';src.mkdir(mode=0o700)
subprocess.run([sys.executable,'-B','stage_major_fixtures.py','generate','--root',str(src/'fixtures'),'--layout','sealed'],check=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=600)
root=src/'root';root.mkdir(mode=0o700);files=[];expected=[]
for i,name in ((1,'synthetic-a'),(2,'synthetic-b')):
    out=root/('admitted-%02d.mp3'%i)
    subprocess.run(['/usr/bin/ffmpeg','-nostdin','-v','error','-i',str(src/'fixtures'/(name+'.wav')),'-map','0:a:0','-codec:a','libmp3lame','-b:a','192k',str(out)],check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=300)
    out.chmod(0o600);h=hashlib.sha256(out.read_bytes()).hexdigest();expected.append(h)
    files.append({'id':'admitted-%02d'%i,'file':out.name,'sha256':h,'bytes':out.stat().st_size})
manifest={'format':'stage-major-admitted-sources/1','private':True,'admission':{'issue':1,'comment_id':'0'},'files':files}
(root/'manifest.json').write_bytes(json.dumps(manifest,sort_keys=True,separators=(',',':')).encode())
receipt={'format':'akg-stage-major-admission/1','repo':'kaicreator-mm/audio-kg','issue':1,'comment_id':'0','comment_sha256':hashlib.sha256(b'DRY RUN on synthetic MP3 sources: a syntactic fixture, never an admission').hexdigest(),
         'expected':expected,'head':head,'tree':tree,'config_sha256':'PENDING','max_tracks':2}   # the config hash is filled in once the config exists
(D/'dry-run-receipt.pending.json').write_text(json.dumps(receipt,sort_keys=True,separators=(',',':')))
print(json.dumps({'status':'SOURCES_READY','tracks':len(files),'bytes':sum(f['bytes'] for f in files),'mp3_seconds':[float(json.loads(subprocess.check_output(['/usr/bin/ffprobe','-v','error','-show_entries','format=duration','-of','json',str(root/f['file'])]))['format']['duration']) for f in files]}))
PYEOF
tail -c 400 "$D/spec-and-sources.json"; echo
PYTHONPATH="$D/repo/tools/music-analysis:$D/repo/pipelines/music-analysis" timeout 1500 "$CPU_PY" -B -m unittest discover -s . -p 'test_*.py' > "$D/tests-research.log" 2>&1 || { tail -20 "$D/tests-research.log"; release; abort "research tests"; }
echo "RESEARCH_TESTS_EXIT=0"; tail -3 "$D/tests-research.log"
mkdir -m 700 "$D/contract"
"$CPU_PY" -B stage_major_config.py build --spec "$D/spec.json" --expect-head "$HEAD_SHA" --expect-tree "$TREE_SHA" --out "$D/contract/config.json" > "$D/contract/build.json" 2>&1 || { tail -c 600 "$D/contract/build.json"; release; abort "config build"; }
CSHA=$(sha256sum "$D/contract/config.json" | cut -d' ' -f1); echo "CONFIG_SHA=$CSHA"
"$CPU_PY" -B - "$D" "$CSHA" <<'PYEOF' || { release; abort "receipt"; }
import json,pathlib,sys
D=pathlib.Path(sys.argv[1]);r=json.loads((D/'dry-run-receipt.pending.json').read_text());r['config_sha256']=sys.argv[2]
(D/'dry-run-receipt.json').write_text(json.dumps(r,sort_keys=True,separators=(',',':')));(D/'dry-run-receipt.pending.json').unlink();(D/'dry-run-receipt.json').chmod(0o600)
bad=dict(r);bad['head']='0'*40;(D/'other-head.json').write_text(json.dumps(bad,sort_keys=True,separators=(',',':')))
PYEOF
RSHA=$(sha256sum "$D/dry-run-receipt.json" | cut -d' ' -f1); echo "RECEIPT_SHA=$RSHA"
# Fail-closed on the host: a receipt for another head is refused before any plan is written.
"$CPU_PY" -B stage_major_config.py plan --config "$D/contract/config.json" --config-sha "$CSHA" --manifest "$D/src/root/manifest.json" --admission "$D/other-head.json" --admission-sha "$(sha256sum "$D/other-head.json" | cut -c1-64)" --out "$D/contract/plan-refused.json" > "$D/contract/plan-refused.log" 2>&1; echo "OTHER_HEAD_PLAN_EXIT=$? (expected non-zero)"; tail -c 300 "$D/contract/plan-refused.log"; echo
[ -e "$D/contract/plan-refused.json" ] && { release; abort "a refused plan was written"; }
"$CPU_PY" -B stage_major_config.py plan --config "$D/contract/config.json" --config-sha "$CSHA" --manifest "$D/src/root/manifest.json" --admission "$D/dry-run-receipt.json" --admission-sha "$RSHA" --out "$D/contract/plan.json" > "$D/contract/plan-build.json" 2>&1 || { tail -c 600 "$D/contract/plan-build.json"; release; abort "plan build"; }
PSHA=$(sha256sum "$D/contract/plan.json" | cut -d' ' -f1); echo "PLAN_SHA=$PSHA plan_format=$(grep -o '"format":"stage-major-admitted/1"' "$D/contract/plan.json" | head -1)"
release
# The entry's double binding (the #226 P2-1 fix): an operator pin that is not the receipt's hash is refused inside
# sealed(), before any work and before any output directory exists.
timeout 600 "$CPU_PY" -B stage_major_run.py cpu-validate --config "$D/contract/config.json" --config-sha "$CSHA" --plan "$D/contract/plan.json" --plan-sha "$PSHA" --fixtures "$D/src/root" --admission "$D/dry-run-receipt.json" --admission-sha 0000000000000000000000000000000000000000000000000000000000000000 --out "$D/cpu-only-validation-refused" --scratch "$D/scratch" > "$D/entry-wrong-sha-refused.log" 2>&1
RC_WS=$?; echo "ENTRY_WRONG_SHA_EXIT=$RC_WS (expected non-zero)"; grep -o "ValueError: file pin: [a-z.]*" "$D/entry-wrong-sha-refused.log" | head -1
[ "$RC_WS" != 0 ] || abort "the entry accepted an operator pin that is not the receipt's hash"
[ -e "$D/cpu-only-validation-refused" ] && abort "a refused entry run created its output directory"
# The entry takes the four locks itself here.
timeout 2400 "$CPU_PY" -B stage_major_run.py cpu-validate --config "$D/contract/config.json" --config-sha "$CSHA" --plan "$D/contract/plan.json" --plan-sha "$PSHA" --fixtures "$D/src/root" --admission "$D/dry-run-receipt.json" --admission-sha "$RSHA" --out "$D/cpu-only-validation-dryrun" --scratch "$D/scratch" > "$D/cpu-only-validation-dryrun.log" 2>&1
RC=$?; echo "CPU_VALIDATE_DRYRUN_EXIT=$RC"; tail -c 900 "$D/cpu-only-validation-dryrun.log"; echo
[ "$RC" = 0 ] || abort "cpu-only validation on synthetic MP3 sources"
echo "report_sha=$(sha256sum "$D/cpu-only-validation-dryrun/report.json" | cut -c1-64) guards_sha=$(sha256sum "$D/cpu-only-validation-dryrun/guards.jsonl" | cut -c1-64)"
echo "clone: tracked modifications $(git -C "$D/repo" status --porcelain --untracked-files=no | wc -l), untracked $(git -C "$D/repo" status --porcelain | wc -l)"
echo "gpu=$(nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader | tr -d ' ') akg_units=$(systemctl --user list-units --type=service --all --no-legend --plain 2>/dev/null | grep -c 'akg-integrated')"
echo "CHECKPOINT done $(date -u +%FT%TZ)"
