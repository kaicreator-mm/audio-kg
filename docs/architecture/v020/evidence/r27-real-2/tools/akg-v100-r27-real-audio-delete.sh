#!/usr/bin/env bash
# S2 condition 12 of kaicreator-mm/audio-kg#228: delete the private audio of
# one real-song batch on the authorized host after the operator readback has
# recorded every artifact hash and equality verdict — the original sources and
# every derived audio file under the batch root (snapshots, separation inputs,
# stems, vocal16). Non-audio evidence stays. Counts and bytes only.
#   usage: ssh cc@192.168.100.200 'bash -s -- <label> <readback sha256 as recorded>' < this script
set -u
L="${1:?label}"; RSHA="${2:?readback sha256}"
R=/home/cc/audio-kg-full-two-r10/operator/research-r27; REAL=$R/real/$L; EV=$REAL/evidence
[ -d "$REAL" ] || { echo "ABORT no batch directory"; exit 2; }
[ -e "$EV/readback.json" ] || { echo "ABORT no readback record"; exit 2; }
[ "$(sha256sum "$EV/readback.json" | cut -d' ' -f1)" = "$RSHA" ] || { echo "ABORT readback sha differs from the recorded one"; exit 2; }
[ -e "$EV/audio-deletion.txt" ] && { echo "ABORT a deletion record exists"; exit 2; }
umask 077
audio () { find "$REAL" -type f \( -iname '*.mp3' -o -iname '*.wav' -o -iname '*.flac' -o -iname '*.m4a' -o -iname '*.ogg' -o -iname '*.opus' -o -iname '*.aac' -o -iname '*.aiff' \) -printf '%s %p\n'; }
{
  echo "audio_deletion_utc=$(date -u +%FT%TZ) label=$L readback_sha256=$RSHA"
  echo "before: $(audio | awk '{n++;s+=$1}END{printf "audio_files=%d audio_bytes=%d",n,s}')"
  audio | awk '{print $2}' | while read -r p; do rm -f -- "$p"; done
  echo "after: $(audio | awk '{n++;s+=$1}END{printf "audio_files=%d audio_bytes=%d",n,s}')"
  echo "remaining files under the batch root: $(find "$REAL" -type f | wc -l), bytes: $(find "$REAL" -type f -printf '%s\n' | awk '{s+=$1}END{printf "%d",s}')"
  echo "by top-level directory: $(for d in sources runs warm evidence; do printf '%s=%s ' "$d" "$(find "$REAL/$d" -type f 2>/dev/null | wc -l)"; done)"
  echo "elsewhere under research-r27 (must be 0): $(find "$R" -path "$REAL" -prune -o -type f \( -iname '*.mp3' -o -iname '*.wav' -o -iname '*.flac' -o -iname '*.m4a' \) -print | wc -l)"
} > "$EV/audio-deletion.txt" 2>&1
cat "$EV/audio-deletion.txt"
grep -q 'after: audio_files=0 audio_bytes=0' "$EV/audio-deletion.txt" || { echo "AUDIO_REMAINS"; exit 3; }
echo "AUDIO_DELETED"
