#!/usr/bin/env bash
# Stream the evidence of one long run from the V100 host to stdout as a tar
# archive: everything under e2e/evidence, the supervision files of every
# phase child under e2e/runs (no audio, no ledger database, no file above
# 4 MiB) and the driver's own files. Read-only on the host.
#   usage: ssh cc@192.168.100.200 'bash -s -- <label>' < this script > evidence.tar
set -u
L="${1:?label}"
R25=/home/cc/audio-kg-full-two-r10/operator/research-r25
cd "$R25/e2e" || { echo "no e2e directory" >&2; exit 2; }
{ find evidence -type f
  find runs -type f -path '*/phase-*' ! -name '*.wav' ! -name '*.sqlite' ! -name '*.sqlite-*' -size -4194304c
  ls "driver-$L.sh" "driver-$L.log" "driver-$L.pid" 2>/dev/null
} | sort | tar -cf - --files-from=-
