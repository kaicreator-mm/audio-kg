#!/usr/bin/env bash
# After the harness's second run (V100): the operator readback of D.7 (#227) —
# it reports what holds and what does not, for any result — the
# row-level and payload-level difference of the first track's two ledgers,
# and the evidence listing. Read-only on the run directory; writes only new
# files under e2e/evidence.
#   usage: ssh cc@192.168.100.200 'bash -s -- <label>' < this script
set -u
L="${1:?label}"
D=/home/cc/audio-kg-full-two-r10/operator/research-r25-harness; E=$D/e2e; EV=$E/evidence; OUT=$E/runs/$L
CPU_PY=/home/cc/audio-kg-mm-pilot-v1/manual-two.vpXAbJ/venv/bin/python
umask 077
echo "post_utc=$(date -u +%FT%TZ) label=$L"
[ -e "$EV/$L-readback-stdout.log" ] && { echo "ABORT readback log exists"; exit 2; }
"$CPU_PY" -I -B "$D/tools/akg-r25h2-readback.py" "$D/repo" "$OUT" /home/cc/audio-kg-full-two-r10/operator/research-r23/e2e/evidence/e2e-r23-3-stage-major/report.json /home/cc/audio-kg-full-two-r10/operator/research-r23/contract-3/config.json /home/cc/audio-kg-full-two-r10/operator/whisper-boundary-196/pipelines/music-analysis/profiles/my.json "$EV/$L-run.log" > "$EV/$L-readback-stdout.log" 2>&1; echo "READBACK_EXIT=$? (0 expected after a complete run; non-zero says which check does not hold)"
python3 -c 'import json,sys
d=json.load(open(sys.argv[1]))
print("ok",d["ok"]);print("checks:",[(c["check"],c["ok"]) for c in d["checks"]])
for s,t in d.get("tracks",{}).items():
    print(s,"integrity",t["integrity"],"wal",t["wal_remnants"],"all_nine_equal",t["all_nine_equal"],"provenance_rows",t["provenance_rows"],"attempt_statuses",t["attempt_statuses"],"served",t.get("served_by_engine"))
    print("  tables",{k:v["equal"] for k,v in t["tables"].items()})
print("pins",d["detail"].get("pins"))' "$EV/$L-readback-stdout.log"
for f in akg-ledger-diff.py akg-payload-diff.py; do [ -f "$D/tools/$f" ] || { echo "ABORT $f missing in tools"; exit 2; }; done
for t in $(ls "$OUT" | grep -E '^synthetic-[ab]$'); do
  "$CPU_PY" -I -B "$D/tools/akg-ledger-diff.py" "$OUT/$t/original.sqlite" "$OUT/$t/served.sqlite" > "$EV/$L-row-diff-$t.txt" 2>&1; echo "ROW_DIFF $t exit=$?"
  "$CPU_PY" -I -B "$D/tools/akg-payload-diff.py" "$OUT/$t/original.sqlite" "$OUT/$t/served.sqlite" harmony_structure knowledge_context > "$EV/$L-payload-diff-$t.txt" 2>&1; echo "PAYLOAD_DIFF $t exit=$?"
done
head -c 900 "$EV/$L-row-diff-synthetic-a.txt" | cut -c1-260; echo; cat "$EV/$L-payload-diff-synthetic-a.txt" | head -6 | cut -c1-260
( cd "$OUT" && find . -type f ! -path '*/work-*' -printf '%s %p\n' | sort -k2 ) > "$EV/$L-out-files.txt" 2>&1
( cd "$EV" && sha256sum "$L"/../runs/"$L"/report.json 2>/dev/null | cut -c1-100 )
ls "$EV" | tr '\n' ' '; echo
