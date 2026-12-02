#!/usr/bin/env bash
# Read-only: is MT-Pruning done and the host free of its work? (condition 5)
date -u +%FT%TZ
nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader
echo "compute_apps=$(nvidia-smi --query-compute-apps=pid --format=csv,noheader,nounits | grep -c .)"
echo "mt_units_all=$(systemctl --user list-units --type=service --type=scope --type=timer --all --no-legend --plain 2>/dev/null | grep -c -E '^(r[0-9]+[-_]|mt-|mt_)')"
echo "mt_timers=$(systemctl --user list-timers --all --no-legend 2>/dev/null | grep -c -E 'r[0-9]+[-_]|mt-')"
echo "mt_procs=$(ps -eo args | grep -E '/\.cache/mt-pruning/|/envs/mt-pruning/|mt-pruning-platform' | grep -vc grep)"
echo "lease_history_lines=$(wc -l < "$HOME/.cache/v100-shared-lease/history.ndjson")"
echo "lease_last=$(tail -1 "$HOME/.cache/v100-shared-lease/history.ndjson" | cut -c1-110)"
