#!/usr/bin/env bash
# Wait until the shared V100 lease is acquirable (quiescent host: locks free,
# no active mt-pruning wave, no mt-pruning processes, GPU memory released),
# re-check after a settle period, then run one bounded batch under the lease.
# Usage: wait_then_run.sh MAX_WAIT_SECONDS -- <v100_lease.sh run args...>
set -uo pipefail
L=$(cd "$(dirname "$0")" && pwd);MAX_WAIT=${1:?max wait seconds};shift;[[ $1 == -- ]] && shift
start=$(date +%s);settle=${V100_LEASE_SETTLE:-20};last=''
# JSON scalar field of the status line, quotes stripped (empty string -> empty).
field(){ printf '%s' "$1" | grep -o "\"$2\":[^,}]*" | head -1 | cut -d: -f2- | tr -d '"'; }
idle(){ # status -> 0 when every quiescence signal is quiet
  local st=$1 load;load=$(field "$st" load1)
  [[ $(field "$st" locks_all_free) == 1 && -z $(field "$st" mt_active_units) && $(field "$st" mt_procs) == 0 && $(field "$st" gpu_used_mib) == 0 ]] && awk -v l="$load" 'BEGIN{exit !(l<6.0)}'
}
while :; do
  st=$(bash "$L/v100_lease.sh" status 2>/dev/null);last=$st
  if idle "$st"; then
    sleep "$settle";st2=$(bash "$L/v100_lease.sh" status 2>/dev/null)
    if idle "$st2"; then echo "QUIESCENT after $(( $(date +%s) - start ))s: $st2" >&2; break; fi
    last=$st2
  fi
  if (( $(date +%s) - start > MAX_WAIT )); then echo "WAIT_TIMEOUT last=$last" >&2; exit 75; fi
  sleep 20
done
exec bash "$L/v100_lease.sh" run "$@"
