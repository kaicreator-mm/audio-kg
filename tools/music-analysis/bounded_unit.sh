#!/usr/bin/env bash
# Run one command as a transient user unit with hard process-tree limits and
# print a one-line JSON receipt (rc, Result, peak memory, CPU time). Used by the
# differential and hard-limit harnesses so every arm runs under identical
# external limits. Exit status is the service's ExecMainStatus (124 on timeout).
#
# The unit uses RemainAfterExit so MemoryPeak/TasksMax stay readable after a
# clean exit (a plain successful unit is garbage-collected before readback);
# we therefore poll for the exited state ourselves instead of systemd-run --wait.
#
# Usage: bounded_unit.sh NAME MEMORY_MAX TASKS_MAX RUNTIME_MAX_SEC -- command [args...]
set -uo pipefail
export XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-/run/user/$(id -u)}
NAME=${1:?name};MEM=${2:?memory max};TASKS=${3:?tasks max};SECS=${4:?runtime max sec};shift 4
[[ $1 == -- ]] && shift
UNIT=$NAME-$$-$RANDOM
t0=$(date +%s%3N)
systemd-run --user --quiet --remain-after-exit --unit="$UNIT" -p MemoryMax="$MEM" -p MemorySwapMax=0 -p TasksMax="$TASKS" -p RuntimeMaxSec="$SECS" -p KillMode=control-group -p Restart=no -p NoNewPrivileges=yes -- "$@" >/dev/null 2>&1 || { printf '{"unit":"%s","rc":125,"result":"start_failed","memory_peak_bytes":null}\n' "$UNIT"; exit 125; }
deadline=$(( $(date +%s) + SECS + 90 ))
while :; do
  read -r active sub ctrl < <(systemctl --user show "$UNIT" -p ActiveState -p SubState -p ControlPID 2>/dev/null | awk -F= '{printf "%s ", $2}')
  if [[ ${ctrl:-0} == 0 && ${sub:-} =~ ^(exited|dead|failed)$ ]]; then break; fi
  if (( $(date +%s) > deadline )); then systemctl --user stop "$UNIT" 2>/dev/null; over=1; break; fi
  sleep 0.5
done
t1=$(date +%s%3N)
declare -A P=()
while IFS='=' read -r k v; do [[ -n $k ]] && P[$k]=$v; done < <(systemctl --user show "$UNIT" -p Result -p ExecMainStatus -p MemoryPeak -p MemoryMax -p CPUUsageNSec -p ActiveState -p SubState -p ControlPID -p TasksMax 2>/dev/null)
rc=${P[ExecMainStatus]:-1};[[ ${P[Result]:-} == timeout ]] && rc=124;[[ ${over:-0} == 1 ]] && rc=125
# The tree is gone when no control PID remains and the service is exited/dead/failed.
tree=false;[[ ${P[ControlPID]:-0} == 0 && ${P[SubState]:-} =~ ^(exited|dead|failed)$ ]] && tree=true
num(){ if [[ ${1:-} =~ ^[0-9]+$ ]]; then printf '%s' "$1"; else printf 'null'; fi; }   # valid JSON number or null
str(){ printf '"%s"' "$(printf '%s' "${1:-}" | sed 's/\\/\\\\/g; s/"/\\"/g')"; }
printf '{"unit":%s,"rc":%s,"result":%s,"exec_main_status":%s,"memory_peak_bytes":%s,"memory_max_bytes":%s,"cpu_nsec":%s,"active_state":%s,"sub_state":%s,"control_pid":%s,"tasks_max":%s,"limits":{"memory_max":%s,"tasks_max":%s,"runtime_max_sec":%s},"wall_ms":%s,"tree_terminated":%s}\n' \
  "$(str "$UNIT")" "$rc" "$(str "${P[Result]:-}")" "$(str "${P[ExecMainStatus]:-}")" "$(num "${P[MemoryPeak]:-}")" "$(num "${P[MemoryMax]:-}")" "$(num "${P[CPUUsageNSec]:-}")" "$(str "${P[ActiveState]:-}")" "$(str "${P[SubState]:-}")" "$(str "${P[ControlPID]:-}")" "$(str "${P[TasksMax]:-}")" "$(num "$MEM")" "$(str "$TASKS")" "$SECS" "$((t1-t0))" "$tree"
systemctl --user stop "$UNIT" 2>/dev/null; systemctl --user reset-failed "$UNIT" 2>/dev/null || true
exit "$rc"
