"""Derive the post script of the second operator readback of the second real-song
sequence from the first post script: the same readback command with the second
form of the readback tool and its own log, without the WAV header record (made
once by the first post script). Every anchor must occur exactly once.
  usage: python patch-real-post2.py <first post script> <second post script>
"""
import hashlib,pathlib,sys
src,dst=sys.argv[1:3]
s=pathlib.Path(src).read_text(encoding='utf-8')
def rep(old,new):
    global s
    assert s.count(old)==1,(s.count(old),old[:80])
    s=s.replace(old,new)
head=s[:s.index('set -u')]
body=s[s.index('set -u'):]
rep_lines=[
 ('[ -e "$EV/wav-headers.jsonl" ] && { echo "ABORT wav header record exists"; exit 2; }\n',''),
 ('[ -e "$EV/readback-stdout.log" ] && { echo "ABORT readback log exists"; exit 2; }','[ -e "$EV/readback-stdout-2.log" ] && { echo "ABORT second readback log exists"; exit 2; }\n[ -e "$EV/readback.json" ] && { echo "ABORT a readback record exists"; exit 2; }'),
 ('echo "post_utc=$(date -u +%FT%TZ) label=$L"','echo "post2_utc=$(date -u +%FT%TZ) label=$L readback_tool_sha256=$(sha256sum "$R/e2e/tools/akg-real-readback2.py" | cut -c1-64)"'),
]
for old,new in rep_lines:
    assert body.count(old)==1,(body.count(old),old[:80]); body=body.replace(old,new)
# drop the WAV header block (from its python call to the "wav files recorded" line)
i=body.index('"$CPU_PY" -I -B "$R/e2e/akg-wav-headers.py"'); j=body.index('wav files recorded:'); j=body.index('\n',j)+1
body=body[:i]+body[j:]
old='"$CPU_PY" -B "$R/e2e/tools/akg-real-readback.py" "$R" "$L"'
assert body.count(old)==1
body=body.replace(old,'"$CPU_PY" -B "$R/e2e/tools/akg-real-readback2.py" "$R" "$L"')
old='> "$EV/readback-stdout.log" 2>&1; echo "READBACK_EXIT=$?"'
assert body.count(old)==1
body=body.replace(old,'> "$EV/readback-stdout-2.log" 2>&1; echo "READBACK2_EXIT=$?"')
old='head -c 2500 "$EV/readback-stdout.log"; echo; echo "..."; tail -n 16 "$EV/readback-stdout.log" | cut -c1-420'
assert body.count(old)==1
body=body.replace(old,'cut -c1-9000 "$EV/readback-stdout-2.log"\n( cd "$EV" && sha256sum stage-major/report.json original-isolated/report.json compare.json readback.json wav-headers.jsonl readback-stdout.log readback-stdout-2.log 2>&1 | cut -c1-110 )')
HEADER='''#!/usr/bin/env bash
# After the first operator readback of the SECOND real-song sequence (real-r27-2)
# stopped in its historical comparison (akg-real-readback.py; its log is kept as
# readback-stdout.log): the second form of the readback (akg-real-readback2.py,
# in research-r27/e2e/tools) writes readback-stdout-2.log and the readback's own
# record. The WAV header record was made once by the first post script and is not
# repeated. Read-only on the run roots; writes only new files under the batch's
# evidence directory. No retry of anything.
#   usage: ssh cc@192.168.100.200 'bash -s -- <label>' < this script
'''
s=HEADER+body
pathlib.Path(dst).write_text(s,encoding='utf-8',newline='\n')
print('written',dst,len(s),'bytes',hashlib.sha256(s.encode()).hexdigest())
