#!/usr/bin/env bash
# After the driver of the SECOND real-song sequence (real-r27-2) has exited (V100): the WAV header
# record (the #228 S2 condition-6 amendment) and the operator readback with
# the historical comparison (S2 condition 7; akg-real-readback.py must be in
# research-r27/e2e/tools). Read-only on the run roots; writes only new files
# under the batch's evidence directory. The stdout of the readback holds
# counts, totals, walls, peaks and equality verdicts only. No audio is deleted
# here: that is the separate, explicit step of S2 condition 12.
#   usage: ssh cc@192.168.100.200 'bash -s -- <label>' < this script
set -u
L="${1:?label}"
R=/home/cc/audio-kg-full-two-r10/operator/research-r27; REAL=$R/real/$L; EV=$REAL/evidence
CPU_PY=/home/cc/audio-kg-mm-pilot-v1/manual-two.vpXAbJ/venv/bin/python
umask 077
[ -d "$REAL" ] || { echo "ABORT no batch directory"; exit 2; }
[ -e "$EV/wav-headers.jsonl" ] && { echo "ABORT wav header record exists"; exit 2; }
[ -e "$EV/readback-stdout.log" ] && { echo "ABORT readback log exists"; exit 2; }
PSHA=$(sha256sum "$REAL/plan.json" | cut -d' ' -f1)
echo "post_utc=$(date -u +%FT%TZ) label=$L"
for arm in stage-major original-isolated; do
  [ -d "$REAL/runs/$arm" ] && echo "arm $arm: $(ls "$REAL/runs/$arm" | grep -c -v '^[0-9a-f]\{8\}-') entries" || echo "arm $arm: NO RUN DIRECTORY"
done
"$CPU_PY" -I -B "$R/e2e/akg-wav-headers.py" "$REAL/runs/stage-major" "$REAL/runs/original-isolated" > "$EV/wav-headers.jsonl" 2>&1; echo "WAV_HEADERS_EXIT=$?"
grep -E '"phase-prepare/' "$EV/wav-headers.jsonl" | sed 's/"fmt": {[^}]*}, //; s/"chunks": \[[^]]*\], //' | cut -c1-330
echo "wav files recorded: $(grep -c '"file"' "$EV/wav-headers.jsonl")"
"$CPU_PY" -B "$R/e2e/tools/akg-real-readback.py" "$R" "$L" 2a1c8f3fa75396d2cc89f49191a8d4ea7e104f07 5117b4d5b03088f8adab7f29ff662710ac3bfd4c "$PSHA" f49c1091aae918aee9394df25efb9fd2565c836c59f6adc8a0f3f81b29160b74 contract-long-3 /home/cc/audio-kg-full-two-r10/gpu-a1-drive-three-201/observations.private.sqlite > "$EV/readback-stdout.log" 2>&1; echo "READBACK_EXIT=$?"
head -c 2500 "$EV/readback-stdout.log"; echo; echo "..."; tail -n 16 "$EV/readback-stdout.log" | cut -c1-420
echo "--- end state"
echo "akg_units=$(systemctl --user list-units --type=service --all --no-legend --plain 2>/dev/null | grep -c akg-integrated)"
nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader | tr -d ' '
echo "compute_apps=$(nvidia-smi --query-compute-apps=pid --format=csv,noheader,nounits | grep -c .)"
for f in "$HOME/.cache/v100-shared-lease/lease.lock" "$HOME/.cache/mt-pruning/r23-admissions/pipeline.lock" "$HOME/.cache/mt-pruning/r23-admissions/batch.lock" "$HOME/audio-kg-full-two-r10/manual-full.lock"; do flock -n "$f" true 2>/dev/null && echo "LOCK FREE $(basename "$f")" || echo "LOCK HELD $(basename "$f")"; done
echo "evidence files: $(ls "$EV" | wc -l)"
