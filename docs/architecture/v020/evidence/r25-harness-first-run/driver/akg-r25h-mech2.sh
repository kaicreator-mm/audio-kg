#!/usr/bin/env bash
set -u
T=$(mktemp -d /tmp/akg-drv-mech.XXXXXX); cd "$T" || exit 2
echo "shell pid=$$ pgid=$(ps -o pgid= -p $$ | tr -d ' ') job_control=$(set -o | grep -E '^pipefail|^monitor' | tr '\n' ' ') bash=$BASH_VERSION setsid=$(setsid --version | head -1) timeout=$(timeout --version | head -1)"
cat > "$T/sleepy.py" <<'PY'
import subprocess,sys,time
p=subprocess.Popen([sys.executable,'-c','import time\nt=0\nwhile True:\n    time.sleep(0.1);t+=0.1\n    print(t,flush=True)'],stdout=subprocess.PIPE,text=True)
for line in p.stdout: pass
PY
setsid timeout 60 python3 "$T/sleepy.py" > "$T/child.log" 2>&1 &
HPID=$!; sleep 1
echo "HPID=$HPID ps: $(ps -o pid=,ppid=,pgid=,sid=,stat=,comm= -p "$HPID")"
echo "tree: $(ps -eo pid=,ppid=,pgid=,sid=,stat=,comm= | awk -v p="$HPID" '$1==p || $3==p || $4==p' | tr '\n' ';')"
PG=$(ps -o pgid= -p "$HPID" | tr -d ' '); echo "PGID=[$PG] equal=$([ "$PG" = "$HPID" ] && echo yes || echo no)"
if [ -n "$PG" ]; then
  kill -STOP -- "-$PG"; sleep 0.3
  echo "frozen: $(ps -eo pid=,ppid=,pgid=,stat=,comm= | awk -v p="$HPID" '$1==p || $3==p' | tr '\n' ';')"
  n1=$(grep -c . "$T/child.log"); sleep 2; n2=$(grep -c . "$T/child.log"); echo "lines frozen before=$n1 after2s=$n2"
  kill -CONT -- "-$PG"; wait "$HPID"; echo "wait rc=$?"
fi
cd /; rm -rf "$T"
