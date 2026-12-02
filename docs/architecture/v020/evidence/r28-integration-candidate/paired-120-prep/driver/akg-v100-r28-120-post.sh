#!/usr/bin/env bash
# After the paired <=120 s driver has exited (V100): the WAV header record of
# every WAV under both arm roots (the C.3 amendment carried forward), the
# operator readback (the operator readback; akg-long-readback.py must be in e2e/tools)
# and the end state. Read-only on the run roots; writes only new files under
# e2e/evidence. No retry of anything: whatever exited non-zero is reported.
#   usage: ssh cc@192.168.100.200 'bash -s -- <label>' < this script
set -u
L="${1:?label}"
R=/home/cc/audio-kg-full-two-r10/operator/research-r28; E=$R/e2e; EV=$E/evidence
CPU_PY=/home/cc/audio-kg-mm-pilot-v1/manual-two.vpXAbJ/venv/bin/python
umask 077
[ -e "$EV/$L-wav-headers.jsonl" ] && { echo "ABORT wav header record exists"; exit 2; }
[ -e "$EV/$L-readback-stdout.log" ] && { echo "ABORT readback log exists"; exit 2; }
echo "post_utc=$(date -u +%FT%TZ) label=$L"
for arm in stage-major original-isolated; do
  [ -d "$E/runs/$L-$arm" ] && echo "arm $arm: $(ls "$E/runs/$L-$arm" | tr '\n' ' ')" || echo "arm $arm: NO RUN DIRECTORY"
done
"$CPU_PY" -I -B "$E/akg-wav-headers.py" "$E/runs/$L-stage-major" "$E/runs/$L-original-isolated" > "$EV/$L-wav-headers.jsonl" 2>&1; echo "WAV_HEADERS_EXIT=$?"
grep -E '"phase-prepare/' "$EV/$L-wav-headers.jsonl" | sed 's/"fmt": {[^}]*}, //; s/"chunks": \[[^]]*\], //' | cut -c1-330
echo "wav files recorded: $(grep -c '"file"' "$EV/$L-wav-headers.jsonl")"
"$CPU_PY" -B "$E/tools/akg-long-readback.py" "$R" "$L" 914110e7952762cef3195e4e1aaea7bb0b69f237 3f8fc78fda3a4588a130fc3a66205b4225803de9 e72b718df11633122df7ac6334d8f7d6b8d0254514c541696859d21178343c13 a26cffe389691e26dd10329c0d5ecfef92bd7e869988a251ef5771ad0f09f10b contract-120 > "$EV/$L-readback-stdout.log" 2>&1; echo "READBACK_EXIT=$?"
head -c 1500 "$EV/$L-readback-stdout.log"; echo; echo "..."; tail -n 16 "$EV/$L-readback-stdout.log" | cut -c1-420
echo "--- end state"
echo "akg_units=$(systemctl --user list-units --type=service --all --no-legend --plain 2>/dev/null | grep -c akg-integrated)"
nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader | tr -d ' '
echo "compute_apps=$(nvidia-smi --query-compute-apps=pid --format=csv,noheader,nounits | grep -c .)"
for f in "$HOME/.cache/v100-shared-lease/lease.lock" "$HOME/.cache/mt-pruning/r23-admissions/pipeline.lock" "$HOME/.cache/mt-pruning/r23-admissions/batch.lock" "$HOME/audio-kg-full-two-r10/manual-full.lock"; do flock -n "$f" true 2>/dev/null && echo "LOCK FREE $(basename "$f")" || echo "LOCK HELD $(basename "$f")"; done
( cd "$EV" && sha256sum "$L-stage-major/report.json" "$L-original-isolated/report.json" "$L-compare.json" "$L-readback.json" "$L-wav-headers.jsonl" 2>&1 | cut -c1-120 )
ls "$EV" | wc -l
