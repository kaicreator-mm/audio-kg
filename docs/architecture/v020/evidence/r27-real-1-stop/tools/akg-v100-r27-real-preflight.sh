#!/usr/bin/env bash
# Preflight of the real-song sequence (V100), before the admitted sequence is
# dispatched: its first two CPU-only and read-only steps, in a scratch
# directory of their own — the private admission receipt and selection for the
# three contents of #202, and stage_major_admitted_fetch.py in VERIFY mode
# (offline scope verification; no transfer, no adoption). The fetch tool has
# not run against the real provider in this code state (the dry run placed its
# MP3s by hand), so this probe exists to find a tool or scope problem before a
# sequence is spent on it. Nothing here acquires, runs or admits anything; the
# admitted sequence repeats these steps in its own directory.
#   usage: ssh cc@192.168.100.200 'bash -s -- <admission comment id> <sha256 of the admission comment body>' < this script
set -ux
COMMENT_ID="${1:?admission comment id}"; COMMENT_SHA="${2:?sha256 of the admission comment body}"
R=/home/cc/audio-kg-full-two-r10/operator/research-r27
ROOT=/home/cc/audio-kg-full-two-r10
CPU_PY=/home/cc/audio-kg-mm-pilot-v1/manual-two.vpXAbJ/venv/bin/python
CODE_HEAD=3c0bae6510501ae4620eceed0d9d9c61b368fc99; CODE_TREE=983e2d3fb2ebf60df89cf1d09d4eeea9f5d13a12
CONTRACT=$R/contract-long-2
CSHA=c5d8e9db82c43c0bb8a1003a23fbf1ad5d343fe56a1f5c15604b72bee631a9b3
SCOPE_SHA=e8daf456cd054657f1d631b9e3e7967f1ea3a34493a2425f3be3cdd8eb036734
ISSUE=228
PF=$R/real-preflight; EV=$PF/evidence
umask 077
abort () { echo "ABORT: $* ($(date -u +%FT%TZ))"; exit 2; }
[ -e "$PF" ] && abort "the preflight directory exists; it is never overwritten"
mkdir -m 700 -p "$PF" && chmod 700 "$PF"; mkdir -m 700 -p "$EV"
echo "PREFLIGHT ISSUE=#$ISSUE COMMENT=$COMMENT_ID start=$(date -u +%FT%TZ) pid=$$"
[ "$(git -C "$R/repo" rev-parse HEAD)" = "$CODE_HEAD" ] || abort "clone is not at CODE_HEAD"
[ "$(git -C "$R/repo" rev-parse 'HEAD^{tree}')" = "$CODE_TREE" ] || abort "clone tree"
[ -z "$(git -C "$R/repo" status --porcelain)" ] || abort "clone not clean"
[ "$(sha256sum "$CONTRACT/config.json" | cut -d' ' -f1)" = "$CSHA" ] || abort "config pin"
cd "$R/repo/tools/music-analysis/research" || abort "cd"
"$CPU_PY" -B - "$ROOT" "$PF" "$ISSUE" "$COMMENT_ID" "$COMMENT_SHA" "$CODE_HEAD" "$CODE_TREE" "$CSHA" "$SCOPE_SHA" > "$EV/01-receipt.json" 2>&1 <<'PYEOF' || { tail -c 600 "$EV/01-receipt.json"; abort "receipt and selection"; }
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
tail -1 "$EV/01-receipt.json" | sed 's/"receipt_sha256":"[0-9a-f]*","selection_sha256":"[0-9a-f]*"/"hashes":"recorded"/'; echo
LINE=$(tail -1 "$EV/01-receipt.json"); RSHA=$(printf '%s' "$LINE" | sed -n 's/.*"receipt_sha256": *"\([0-9a-f]\{64\}\)".*/\1/p'); SSHA=$(printf '%s' "$LINE" | sed -n 's/.*"selection_sha256": *"\([0-9a-f]\{64\}\)".*/\1/p')   # json.dumps default separators put a space after the colon
[ "${#RSHA}" = 64 ] && [ "${#SSHA}" = 64 ] || abort "receipt or selection hash not reported"
FETCH=(--root "$ROOT" --scope-sha256 "$SCOPE_SHA" --admission "$PF/admission.json" --admission-sha256 "$RSHA" --config-sha256 "$CSHA" --expect-head "$CODE_HEAD" --expect-tree "$CODE_TREE" --selection "$PF/selection.json" --selection-sha256 "$SSHA" --out "$PF/sources" --date "$(TZ=Asia/Yangon date +%F)")
"$CPU_PY" -B stage_major_admitted_fetch.py "${FETCH[@]}" --mode verify > "$EV/02-fetch-verify.log" 2>&1
RC=$?; echo "VERIFY_EXIT=$RC"; tail -c 700 "$EV/02-fetch-verify.log" | sed 's/"[0-9a-f]\{64\}"/"<hash>"/g'; echo
echo "sources dir created by verify mode: $([ -e "$PF/sources" ] && echo yes || echo no)"
[ -z "$(git -C "$R/repo" status --porcelain)" ] && echo "clone clean" || echo "CLONE NOT CLEAN"
echo "PREFLIGHT done $(date -u +%FT%TZ) verify_exit=$RC"
exit $RC
