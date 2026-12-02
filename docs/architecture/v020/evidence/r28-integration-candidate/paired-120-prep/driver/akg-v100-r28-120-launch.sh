#!/usr/bin/env bash
# Start the detached driver of the paired <=120 s run on the V100 host. The driver file must
# already be on the host (uploaded and hashed separately).
#   usage: ssh cc@192.168.100.200 'bash -s -- <label> "<admission url>" <driver sha256>' < this script
set -u
LABEL="${1:?label}"; ADMISSION="${2:?admission url}"; DSHA="${3:?driver sha256}"
R28=/home/cc/audio-kg-full-two-r10/operator/research-r28; E2E=$R28/e2e
D=$E2E/driver-$LABEL.sh; LOG=$E2E/driver-$LABEL.log; PIDF=$E2E/driver-$LABEL.pid
[ "$(sha256sum "$D" | cut -d' ' -f1)" = "$DSHA" ] || { echo "ABORT driver sha differs"; exit 2; }
[ -e "$LOG" ] && { echo "ABORT a driver log already exists for this label"; exit 2; }
[ -e "$PIDF" ] && { echo "ABORT a pid file already exists for this label"; exit 2; }
[ -e "$E2E/evidence/$LABEL-00-precheck.log" ] && { echo "ABORT evidence already exists for this label"; exit 2; }
umask 077
cd "$E2E" || exit 2
setsid nohup bash "$D" "$ADMISSION" "$LABEL" > "$LOG" 2>&1 < /dev/null &
echo $! > "$PIDF"
sleep 3
PID=$(cat "$PIDF")
echo "driver_pid=$PID alive=$(kill -0 "$PID" 2>/dev/null && echo yes || echo no) log=$LOG utc=$(date -u +%FT%TZ)"
head -c 600 "$LOG"
