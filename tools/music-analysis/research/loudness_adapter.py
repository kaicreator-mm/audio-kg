"""Research-only FFmpeg measurement adapter: never normalize source or infer quality."""
import hashlib,json,math,pathlib,re,shutil,subprocess
from paired_contracts import check
P=pathlib.Path
FFMPEG='bdf6aabffdba7411edff8d36c389d695257fcdf823d196020176e117612862f6'
def sha(p):
    with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def parse(stderr):
    blocks=re.findall(r'\{\s*"input_i".*?\}',stderr,re.S)
    check(len(blocks)==1,'exact loudnorm report')
    r=json.loads(blocks[0]);out={}
    for src,dst in [('input_i','integrated_lufs'),('input_tp','true_peak_dbtp'),('input_lra','loudness_range_lu'),('input_thresh','gate_threshold_lufs')]:
        x=float(r[src]);check(not math.isnan(x) and x!=math.inf,'nonfinite metric')
        out[dst]=x if math.isfinite(x) else None
    check(out['loudness_range_lu'] is None or out['loudness_range_lu']>=0,'negative range')
    if out['integrated_lufs'] is None:
        # No integrated level under the gate; never translate -inf to zero.
        out['status']='INTEGRATED_LEVEL_UNAVAILABLE'
    else:out['status']='CANDIDATE_MEASUREMENT'
    return out
def measure(path,expected_sha,expected_ffmpeg=FFMPEG):
    p=P(path);ff=P(shutil.which('ffmpeg')).resolve()
    check(p.is_file() and not p.is_symlink() and 0<p.stat().st_size<=64*1024**2 and sha(p)==expected_sha,'source pin')
    check(sha(ff)==expected_ffmpeg,'decoder pin')
    q=subprocess.run([str(ff),'-hide_banner','-nostdin','-i',str(p),'-map','0:a:0','-t','600','-af','loudnorm=I=-23:TP=-2:LRA=7:print_format=json','-f','null','-'],capture_output=True,text=True,check=True,timeout=120)
    check(sha(p)==expected_sha and sha(ff)==expected_ffmpeg,'identity drift')
    return parse(q.stderr)|{'source_sha256':expected_sha,'ffmpeg_sha256':expected_ffmpeg,'acceptedClaims':0,'scope':'CANDIDATE_NOT_CALIBRATED'}
