#!/usr/bin/env bash
# After the first operator readback of the paired <=120 s run stopped at its plan check
# (akg-long-readback.py, the form the admission of audio-kg #232 pinned: `ValueError: long
# plan`, read no arm, wrote nothing; its log is kept as readback-stdout.log; the WAV header
# record the same post script made first is kept and not repeated): the second form of the
# readback (akg-120-readback.py in e2e/tools, derived by a recorded patch and differing only in
# the plan-specific constants) writes readback-stdout-2.log and the readback's own record.
# Read-only on the run roots; writes only new files under e2e/evidence. No retry of anything:
# whatever exited non-zero is reported.
#   usage: ssh cc@192.168.100.200 'bash -s -- <label>' < this script
set -u
L="${1:?label}"
R=/home/cc/audio-kg-full-two-r10/operator/research-r28; E=$R/e2e; EV=$E/evidence
CPU_PY=/home/cc/audio-kg-mm-pilot-v1/manual-two.vpXAbJ/venv/bin/python
umask 077
[ -e "$EV/$L-readback-stdout-2.log" ] && { echo "ABORT second readback log exists"; exit 2; }
[ -e "$EV/$L-readback.json" ] && { echo "ABORT a readback record exists"; exit 2; }
[ -f "$E/tools/akg-120-readback.py" ] || { echo "ABORT second-form readback tool missing"; exit 2; }
echo "post2_utc=$(date -u +%FT%TZ) label=$L readback_tool_sha256=$(sha256sum "$E/tools/akg-120-readback.py" | cut -c1-64)"
"$CPU_PY" -B "$E/tools/akg-120-readback.py" "$R" "$L" 914110e7952762cef3195e4e1aaea7bb0b69f237 3f8fc78fda3a4588a130fc3a66205b4225803de9 e72b718df11633122df7ac6334d8f7d6b8d0254514c541696859d21178343c13 a26cffe389691e26dd10329c0d5ecfef92bd7e869988a251ef5771ad0f09f10b contract-120 > "$EV/$L-readback-stdout-2.log" 2>&1; echo "READBACK2_EXIT=$?"
cut -c1-1500 "$EV/$L-readback-stdout-2.log"
echo "--- end state"
echo "akg_units=$(systemctl --user list-units --type=service --all --no-legend --plain 2>/dev/null | grep -c akg-integrated)"
nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader | tr -d ' '
echo "compute_apps=$(nvidia-smi --query-compute-apps=pid --format=csv,noheader,nounits | grep -c .)"
for f in "$HOME/.cache/v100-shared-lease/lease.lock" "$HOME/.cache/mt-pruning/r23-admissions/pipeline.lock" "$HOME/.cache/mt-pruning/r23-admissions/batch.lock" "$HOME/audio-kg-full-two-r10/manual-full.lock"; do flock -n "$f" true 2>/dev/null && echo "LOCK FREE $(basename "$f")" || echo "LOCK HELD $(basename "$f")"; done
( cd "$EV" && sha256sum "$L-stage-major/report.json" "$L-original-isolated/report.json" "$L-compare.json" "$L-readback.json" "$L-wav-headers.jsonl" "$L-readback-stdout.log" "$L-readback-stdout-2.log" 2>&1 | cut -c1-120 )
