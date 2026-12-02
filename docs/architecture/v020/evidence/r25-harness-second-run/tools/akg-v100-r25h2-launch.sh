#!/usr/bin/env bash
# Start the detached driver of the harness's second run on the V100 host. The driver file and
# the bundle must already be on the host (uploaded and hashed separately).
#   usage: ssh cc@192.168.100.200 'bash -s -- <label> "<admission comment url>" <driver sha256>' < this script
#   rehearsal: ssh cc@192.168.100.200 'PRECHECK_ONLY=1 bash <D>/tools/akg-v100-r25h2-run.sh none precheck-<n>'   (foreground, no GPU)
set -u
LABEL="${1:?label}"; ADMISSION="${2:?admission url}"; DSHA="${3:?driver sha256}"
D=/home/cc/audio-kg-full-two-r10/operator/research-r25-harness; E2E=$D/e2e
DR=$D/tools/akg-v100-r25h2-run.sh; LOG=$E2E/driver-$LABEL.log; PIDF=$E2E/driver-$LABEL.pid
[ "$(sha256sum "$DR" | cut -d' ' -f1)" = "$DSHA" ] || { echo "ABORT driver sha differs"; exit 2; }
[ -e "$LOG" ] && { echo "ABORT a driver log already exists for this label"; exit 2; }
[ -e "$PIDF" ] && { echo "ABORT a pid file already exists for this label"; exit 2; }
[ -e "$E2E/evidence/$LABEL-00-precheck.log" ] && { echo "ABORT evidence already exists for this label"; exit 2; }
[ -e "$E2E/runs/$LABEL" ] && { echo "ABORT a run directory already exists for this label"; exit 2; }
umask 077
mkdir -m 700 -p "$E2E"
cd "$D" || exit 2
setsid nohup bash "$DR" "$ADMISSION" "$LABEL" > "$LOG" 2>&1 < /dev/null &
echo $! > "$PIDF"
sleep 3
PID=$(cat "$PIDF")
echo "driver_pid=$PID alive=$(kill -0 "$PID" 2>/dev/null && echo yes || echo no) log=$LOG utc=$(date -u +%FT%TZ)"
head -c 600 "$LOG"
