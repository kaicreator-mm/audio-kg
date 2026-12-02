#!/usr/bin/env bash
# Stream the evidence of one harness run from the V100 host to stdout as a tar
# archive: everything under e2e/evidence, the driver's own files, and the
# harness out directory without the per-track work directories (no audio).
# Read-only on the host.
#   usage: ssh cc@192.168.100.200 'bash -s -- <label>' < this script > evidence.tar
set -u
L="${1:?label}"
D=/home/cc/audio-kg-full-two-r10/operator/research-r25-harness
cd "$D/e2e" || { echo "no e2e directory" >&2; exit 2; }
{ find evidence -type f
  find "runs/$L" -type f ! -path '*/work-*'
  ls "driver-$L.sh" "driver-$L.log" "driver-$L.pid" 2>/dev/null
} | sort | tar -cf - --files-from=-
