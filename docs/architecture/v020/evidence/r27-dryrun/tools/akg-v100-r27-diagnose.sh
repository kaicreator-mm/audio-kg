# Offline diagnosis on SYNTHETIC sources only (the dry-run directory): where
# does the candidate's CPU acoustic stage spend 17.5 s on a 4 s MP3? CPU only,
# no GPU, no lock, no real song. Prints timings and a profile of the 4 s MP3.
set -u
D=/home/cc/audio-kg-full-two-r10/operator/research-r27-dryrun
CPU_PY=/home/cc/audio-kg-mm-pilot-v1/manual-two.vpXAbJ/venv/bin/python
export CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1 NUMBA_CACHE_DIR="$D/scratch/numba-cache" NUMBA_NUM_THREADS=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
cd "$D/repo/pipelines/music-analysis" || exit 2
"$CPU_PY" -B - "$D" > "$D/diagnosis-acoustic.log" 2>&1 <<'PYEOF'
import cProfile,io,json,pathlib,pstats,sys,tempfile,time
D=pathlib.Path(sys.argv[1]);cfg=json.loads((D/'contract/config.json').read_text(encoding='utf-8'))
sys.path[:0]=[cfg['producer'],cfg['candidate']]
from shared_pipeline.runtime import Runtime
from shared_pipeline import candidate as c
from shared_pipeline.context import SourceSnapshot,DecodeContext,SharedFeatureContext
rt=Runtime(pathlib.Path(cfg['producer']),cfg['cpu_pins'])
def one(src,label,profile=False):
    with tempfile.TemporaryDirectory(dir=str(D/'scratch')) as td:
        snap=SourceSnapshot(src,pathlib.Path(td),__import__('hashlib').sha256(src.read_bytes()).hexdigest(),192*1024**2)
        t=time.perf_counter();dec=DecodeContext(snap,rt,duration='long-360');ctx=SharedFeatureContext(dec);tp=time.perf_counter()-t
        pr=cProfile.Profile()
        if profile:pr.enable()
        t=time.perf_counter();out=c.acoustic(ctx);ta=time.perf_counter()-t
        if profile:pr.disable()
        print('%-26s probe=%.2fs acoustic=%.2fs decoded_samples=%d meta_duration=%.3f'%(label,tp,ta,len(ctx.y),dec.meta['duration_s']),flush=True)
        return pr
one(D/'src/root/admitted-02.mp3','mp3 96 s (first in process)')
one(D/'src/root/admitted-01.mp3','mp3 4 s')
one(D/'src/fixtures/synthetic-a.wav','wav 4 s')
one(D/'src/fixtures/synthetic-b.wav','wav 96 s')
pr=one(D/'src/root/admitted-01.mp3','mp3 4 s (profiled)',profile=True)
s=io.StringIO();pstats.Stats(pr,stream=s).sort_stats('cumulative').print_stats(28);print(s.getvalue())
s=io.StringIO();pstats.Stats(pr,stream=s).sort_stats('tottime').print_stats(14);print(s.getvalue())
PYEOF
RC=$?; echo "DIAGNOSIS_EXIT=$RC"; cat "$D/diagnosis-acoustic.log" | cut -c1-200 | head -90
