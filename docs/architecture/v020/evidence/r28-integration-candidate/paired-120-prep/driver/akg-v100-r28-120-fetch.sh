#!/usr/bin/env bash
# Stream the evidence of one paired <=120 s run (R28 branch) from the V100 host to
# stdout as a tar archive: everything under e2e/evidence, the supervision
# files of every phase child under e2e/runs (no audio, no ledger database, no
# file above 4 MiB), the tools directory and the driver's own files. Read-only
# on the host.
#   usage: ssh cc@192.168.100.200 'bash -s -- <label>' < this script > evidence.tar
set -u
L="${1:?label}"
R=/home/cc/audio-kg-full-two-r10/operator/research-r28
cd "$R/e2e" || { echo "no e2e directory" >&2; exit 2; }
{ find evidence -type f
  find runs -type f -path '*/phase-*' ! -name '*.wav' ! -name '*.sqlite' ! -name '*.sqlite-*' -size -4194304c
  find tools -type f
  ls "driver-$L.sh" "driver-$L.log" "driver-$L.pid" "driver-precheck-1.log" "akg-wav-headers.py" 2>/dev/null
} | sort | tar -cf - --files-from=-
