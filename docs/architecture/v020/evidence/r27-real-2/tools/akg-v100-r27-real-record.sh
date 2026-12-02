#!/usr/bin/env bash
# Stream the publishable record of one real-song batch from the V100 host as a
# tar archive, sanitized on the host. Included: the batch's evidence directory
# except its plan-build output (which names private hashes); each arm's report,
# guards and the thirteen named supervision files of every phase — never a
# per-track artifact directory, a ledger database or an audio file; the driver's
# log and pid; the tools, verbatim. Before a byte leaves the host every
# 64-digit hexadecimal string is replaced by "<sha256>" and, in the fetch logs,
# every 32-digit one by "<hex32>": no content hash, artifact hash or provider
# digest is transferred, so equality verdicts are read from the readback's own
# output, not from hashes. The warm-up directory, the admission, selection and
# plan files and the source root are never read. Read-only on the batch; writes
# only under a private temporary directory that is removed afterwards.
#   usage: ssh cc@192.168.100.200 'bash -s -- <label>' < this script > record.tar
set -u
L="${1:?label}"
R=/home/cc/audio-kg-full-two-r10/operator/research-r27; REAL=$R/real/$L; EV=$REAL/evidence
[ -d "$EV" ] || { echo "no evidence directory" >&2; exit 2; }
umask 077; TMP=$(mktemp -d "$HOME/.cache/akg-record.XXXXXX"); trap 'rm -rf "$TMP"' EXIT
RCD="$TMP/record"; mkdir -p "$RCD/evidence" "$RCD/tools"
copy () {  # copy_masked <source> <destination under the record>
  local s="$1" d="$RCD/$2"
  [ -f "$s" ] || return 0
  mkdir -p "$(dirname "$d")"
  case "$s" in */03-fetch.log|*/02-fetch-verify.log) sed -E 's/[0-9a-f]{64}/<sha256>/g; s/[0-9a-f]{32}/<hex32>/g' "$s" > "$d";; *) sed -E 's/[0-9a-f]{64}/<sha256>/g' "$s" > "$d";; esac
}
SUPERVISION="request.json child-result.json child-timing.json supervision.json manager-launch.json manager-start.json manager-end.json manager-retired.json cgroup-start.json cgroup-observed.json resource-samples.jsonl child-stdout.txt child-stderr.txt"
# The thirteen supervision files of every phase live in the run root's phase directories, next to the per-track
# artifact directories (admitted-NN/), which are never read: only the named files are copied.
for arm in stage-major original-isolated; do
  for p in "$REAL/runs/$arm"/phase-*; do
    [ -d "$p" ] || continue; pn=$(basename "$p")
    for s in $SUPERVISION; do copy "$p/$s" "runs/$arm/$pn/$s"; done
  done
done
copy "$REAL/warm/cpu/report.json" "warm/cpu-report.json"; copy "$REAL/warm/cpu/guards.jsonl" "warm/cpu-guards.jsonl"
for f in "$EV"/*; do
  n=$(basename "$f")
  [ "$n" = 04-plan-build.json ] && continue
  if [ -d "$f" ]; then
    case "$n" in
      stage-major|original-isolated)
        copy "$f/report.json" "evidence/$n/report.json"; copy "$f/guards.jsonl" "evidence/$n/guards.jsonl";;
    esac
  else
    copy "$f" "evidence/$n"
  fi
done
cp "$R/e2e/driver-$L.log" "$RCD/driver.log" 2>/dev/null && sed -i -E 's/[0-9a-f]{64}/<sha256>/g' "$RCD/driver.log"
cp "$R/e2e/driver-$L.pid" "$RCD/driver.pid" 2>/dev/null
for t in "$R/e2e/tools/akg-v100-r27-real2-run.sh" "$R/e2e/tools/akg-real-readback.py" "$R/e2e/tools/akg-v100-r27-real-audio-delete.sh" "$R/e2e/akg-wav-headers.py"; do cp "$t" "$RCD/tools/" 2>/dev/null; done
# what exists under the batch root and was not copied: names and sizes only
{ echo "not copied (names and byte sizes only; read on the host, never transferred):"; ( cd "$REAL" && find warm sources runs -type f -printf '%s %p\n' 2>/dev/null | sort -k2 ); printf '%s %s\n' "$(stat -c %s "$REAL/admission.json" 2>/dev/null)" admission.json "$(stat -c %s "$REAL/selection.json" 2>/dev/null)" selection.json "$(stat -c %s "$REAL/plan.json" 2>/dev/null)" plan.json "$(stat -c %s "$REAL/admission-wrong-head.json" 2>/dev/null)" admission-wrong-head.json "$(stat -c %s "$EV/04-plan-build.json" 2>/dev/null)" evidence/04-plan-build.json; echo "per-track artifact directories and ledger databases under the arms' evidence and run roots: $(find "$EV" "$REAL/runs" -type f \( -name '*.sqlite' -o -path '*/phase-*/*' \) ! -path '*/phase-*/request.json' 2>/dev/null | wc -l) files"; } > "$RCD/NOT-COPIED.txt"
( cd "$TMP" && find record -type f -printf '%s %p\n' | sort -k2 ) > "$RCD/RECORD-FILES.txt"
tar -cf - -C "$TMP" record
