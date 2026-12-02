#!/usr/bin/env bash
# Start the detached driver of the SECOND real-song sequence (real-r27-2, under the
# readmission of audio-kg#230) on the V100 host. The driver
# file must already be on the host (uploaded and hashed separately).
#   usage: ssh cc@192.168.100.200 'bash -s -- <label> <admission comment id> <sha256 of the admission comment body> <driver sha256>' < this script
set -u
LABEL="${1:?label}"; COMMENT_ID="${2:?admission comment id}"; COMMENT_SHA="${3:?sha256 of the admission comment body}"; DSHA="${4:?driver sha256}"
R=/home/cc/audio-kg-full-two-r10/operator/research-r27; REAL=$R/real; E2E=$R/e2e
DR=$E2E/tools/akg-v100-r27-real2-run.sh; LOG=$E2E/driver-$LABEL.log; PIDF=$E2E/driver-$LABEL.pid
[ "$(sha256sum "$DR" | cut -d' ' -f1)" = "$DSHA" ] || { echo "ABORT driver sha differs"; exit 2; }
[ -e "$LOG" ] && { echo "ABORT a driver log already exists for this label"; exit 2; }
[ -e "$PIDF" ] && { echo "ABORT a pid file already exists for this label"; exit 2; }
[ -e "$REAL/$LABEL" ] && { echo "ABORT a batch directory already exists for this label"; exit 2; }
umask 077
cd "$R/repo/tools/music-analysis/research" || exit 2
setsid nohup bash "$DR" "$LABEL" "$COMMENT_ID" "$COMMENT_SHA" > "$LOG" 2>&1 < /dev/null &
echo $! > "$PIDF"
sleep 3
PID=$(cat "$PIDF")
echo "driver_pid=$PID alive=$(kill -0 "$PID" 2>/dev/null && echo yes || echo no) log=$LOG utc=$(date -u +%FT%TZ)"
head -c 400 "$LOG"
