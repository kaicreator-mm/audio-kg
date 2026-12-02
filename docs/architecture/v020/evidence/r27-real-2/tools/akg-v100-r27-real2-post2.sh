#!/usr/bin/env bash
# After the first operator readback of the SECOND real-song sequence (real-r27-2)
# stopped in its historical comparison (akg-real-readback.py; its log is kept as
# readback-stdout.log): the second form of the readback (akg-real-readback2.py,
# in research-r27/e2e/tools) writes readback-stdout-2.log and the readback's own
# record. The WAV header record was made once by the first post script and is not
# repeated. Read-only on the run roots; writes only new files under the batch's
# evidence directory. No retry of anything.
#   usage: ssh cc@192.168.100.200 'bash -s -- <label>' < this script
set -u
L="${1:?label}"
R=/home/cc/audio-kg-full-two-r10/operator/research-r27; REAL=$R/real/$L; EV=$REAL/evidence
CPU_PY=/home/cc/audio-kg-mm-pilot-v1/manual-two.vpXAbJ/venv/bin/python
umask 077
[ -d "$REAL" ] || { echo "ABORT no batch directory"; exit 2; }
[ -e "$EV/readback-stdout-2.log" ] && { echo "ABORT second readback log exists"; exit 2; }
[ -e "$EV/readback.json" ] && { echo "ABORT a readback record exists"; exit 2; }
PSHA=$(sha256sum "$REAL/plan.json" | cut -d' ' -f1)
echo "post2_utc=$(date -u +%FT%TZ) label=$L readback_tool_sha256=$(sha256sum "$R/e2e/tools/akg-real-readback2.py" | cut -c1-64)"
for arm in stage-major original-isolated; do
  [ -d "$REAL/runs/$arm" ] && echo "arm $arm: $(ls "$REAL/runs/$arm" | grep -c -v '^[0-9a-f]\{8\}-') entries" || echo "arm $arm: NO RUN DIRECTORY"
done
"$CPU_PY" -B "$R/e2e/tools/akg-real-readback2.py" "$R" "$L" 2a1c8f3fa75396d2cc89f49191a8d4ea7e104f07 5117b4d5b03088f8adab7f29ff662710ac3bfd4c "$PSHA" f49c1091aae918aee9394df25efb9fd2565c836c59f6adc8a0f3f81b29160b74 contract-long-3 /home/cc/audio-kg-full-two-r10/gpu-a1-drive-three-201/observations.private.sqlite > "$EV/readback-stdout-2.log" 2>&1; echo "READBACK2_EXIT=$?"
cut -c1-9000 "$EV/readback-stdout-2.log"
( cd "$EV" && sha256sum stage-major/report.json original-isolated/report.json compare.json readback.json wav-headers.jsonl readback-stdout.log readback-stdout-2.log 2>&1 | cut -c1-110 )
echo "--- end state"
echo "akg_units=$(systemctl --user list-units --type=service --all --no-legend --plain 2>/dev/null | grep -c akg-integrated)"
nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader | tr -d ' '
echo "compute_apps=$(nvidia-smi --query-compute-apps=pid --format=csv,noheader,nounits | grep -c .)"
for f in "$HOME/.cache/v100-shared-lease/lease.lock" "$HOME/.cache/mt-pruning/r23-admissions/pipeline.lock" "$HOME/.cache/mt-pruning/r23-admissions/batch.lock" "$HOME/audio-kg-full-two-r10/manual-full.lock"; do flock -n "$f" true 2>/dev/null && echo "LOCK FREE $(basename "$f")" || echo "LOCK HELD $(basename "$f")"; done
echo "evidence files: $(ls "$EV" | wc -l)"
