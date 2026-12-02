#!/usr/bin/env bash
# Diagnosis on V100 (CPU only, synthetic input, no lock, no GPU): is
# features.harmonic_structure's vector the same in a plain process, with one
# BLAS/numba thread, and inside a user unit with the sealed cpu-phase limits?
# Each variant runs several times; the vector's sha256 is compared, and with
# the two vectors of the harness's first run.
#   usage: ssh cc@192.168.100.200 'bash -s' < this script
set -u
D=/home/cc/audio-kg-full-two-r10/operator/research-r25-harness; REPO=$D/repo; OUT=$D/diag-hs
CPU_PY=/home/cc/audio-kg-mm-pilot-v1/manual-two.vpXAbJ/venv/bin/python
WAV=/home/cc/audio-kg-full-two-r10/operator/research-r23/fixtures/synthetic-a.wav
umask 077
[ -e "$OUT" ] && { echo "ABORT diag dir exists"; exit 2; }
mkdir -m 700 -p "$OUT"; mkdir -m 700 -p "$OUT/numba-cache"
[ -f "$D/tools/akg-hs-repro.py" ] || { echo "ABORT akg-hs-repro.py is not in $D/tools"; exit 2; }
echo "diag_utc=$(date -u +%FT%TZ) nproc=$(nproc) python=$CPU_PY"
run () {  # label, then the command
  local label="$1"; shift
  for i in 1 2 3; do
    NUMBA_CACHE_DIR="$OUT/numba-cache" "$@" -B "$D/tools/akg-hs-repro.py" "$REPO/pipelines/music-analysis" "$WAV" > "$OUT/$label-$i.json" 2> "$OUT/$label-$i.err"; echo "$label-$i exit=$? $(python3 -c 'import json,sys;d=json.load(open(sys.argv[1]));print(d["vector_sha256"][:16],d["v12"],d["v25"],"blas",d["env"].get("blas"),"numba_threads",d["env"].get("numba_threads"),"omp",d["env"].get("OMP_NUM_THREADS"))' "$OUT/$label-$i.json" 2>/dev/null || tail -c 200 "$OUT/$label-$i.err")"
  done
}
run plain "$CPU_PY"
run one-thread env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMBA_NUM_THREADS=1 "$CPU_PY"
run cpu-limits systemd-run --user --quiet --wait --pipe --collect -p MemoryMax=6G -p MemorySwapMax=0 -p TasksMax=128 --setenv=NUMBA_CACHE_DIR="$OUT/numba-cache" "$CPU_PY"
# the two vectors of the harness's first run (read-only), for comparison
"$CPU_PY" -B - "$D/e2e/runs/harness-1/synthetic-a" <<'PY' > "$OUT/harness-vectors.txt" 2>&1
import hashlib,json,pathlib,sqlite3,sys
w=pathlib.Path(sys.argv[1])
for n in ('original','served'):
    db=sqlite3.connect('file:'+str((w/(n+'.sqlite')).resolve())+'?mode=ro&immutable=1',uri=True)
    v=json.loads(db.execute("SELECT payload FROM stage WHERE name='harmony_structure'").fetchone()[0])['vector']
    print(n,hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':')).encode()).hexdigest(),v[12],v[25])
PY
echo "--- harness run's two vectors:"; cat "$OUT/harness-vectors.txt"
echo "--- distinct vector hashes across the nine runs:"; cat "$OUT"/*.json | python3 -c 'import json,sys
for l in sys.stdin:
    d=json.loads(l);print(d["vector_sha256"][:16],d["v12"],d["v25"])' | sort | uniq -c
