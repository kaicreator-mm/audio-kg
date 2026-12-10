"""Fixed expanded PJS DEV comparison; no heldout access or output-based selection."""
import hashlib,json,pathlib,sys,shutil,time
import numpy as np
from scipy.io import wavfile
from .vocal_local_timing import edit_local_timing
from .vocal_timing_baseline import atempo_local,binary,FFMPEG_SHA
from .evaluate_v02_r4_local_timing import select,rms
from .evaluate_v02_r4_note_center_correction import normalized
from .evaluate_v02_r4_local_pitch_edit import pitch,sha
from .vocal_swift_f0 import SwiftPitch
from .evaluate_v02_r31_pitch_render import PIN
def boundaries(lab,n):
    # HTK 100ns ticks; strict no gap, overlap or endpoint excess.
    rows=[]
    for line in lab.decode("utf-8").splitlines():
        if not line.strip():continue
        a,b,_=line.split(maxsplit=2);a=int(a);b=int(b)
        if a<0 or b<=a or b*48000>n*10000000 or (rows and a!=rows[-1][1]):raise ValueError("strict annotation geometry")
        rows.append((a,b))
    if len(rows)<2:raise ValueError("annotation support")
    return [(a*48000+5000000)//10000000 for a,_ in rows[1:]]
def main(root,out):
    raw=(root/"manifest.json").read_bytes()
    if sha(raw)!=PIN:raise ValueError("manifest pin")
    records={r["ordinal"]:r for r in json.loads(raw)["rows"]}
    model=SwiftPitch();rows=[];begin=time.monotonic();out.mkdir(mode=0o700,exist_ok=False)
    try:
        for i in (31,41,61,71):
            r=records[i];f=root/f"pjs{i:03d}.wav";lab=(root/f"pjs{i:03d}.lab").read_bytes()
            if r["split"]!="dev" or sha(f.read_bytes())!=r["audio_sha256"] or sha(lab)!=r["label_sha256"] or hashlib.sha1(b"blob "+str(len(lab)).encode()+b"\0"+lab).hexdigest()!=r["label_blob"]:raise ValueError("source/label pin")
            x=normalized(f);p=pitch(x,model);region=select(p,len(x));row=dict(ordinal=i,source_sha256=r["audio_sha256"],label_sha256=r["label_sha256"],label_blob=r["label_blob"],reference_pcm_sha256=sha(x.tobytes()),frames=len(x))
            bs=boundaries(lab,len(x))
            if region is None:rows.append(dict(row,state="ABSTAIN_NO_VOICED_SUPPORT"));continue
            a,b=region;mid=(a+b)//2
            candidates=[s for s in bs if min(s-a,b-s,s+1920-a,b-s-1920)>=9600]
            if not candidates:rows.append(dict(row,state="ABSTAIN_NO_LABEL_ANCHOR",region=[a,b]));continue
            s=min(candidates,key=lambda k:(abs(k-mid),k));d=s+1920
            ticks=np.array([t for t,h in p if a+4800<=t*3<b-4800 and h>0])
            if len(ticks)<12:rows.append(dict(row,state="ABSTAIN_REFERENCE_SUPPORT"));continue
            mapped=np.interp(ticks*3,[a,d,b],[a,s,b]);ref=np.interp(mapped/3,p[:,0],p[:,1])
            if np.any(ref<=0):rows.append(dict(row,state="ABSTAIN_UNVOICED_REFERENCE"));continue
            target=np.array([rms(x,t) for t in mapped]);e0=float(np.mean(abs(np.array([rms(x,t*3) for t in ticks])-target)))
            row.update(state="ATTEMPTED",source_anchors=[a,s,b],target_anchors=[a,d,b],fixed_ticks=[int(t) for t in ticks],reference_frames=len(ticks),bypass_log_rms_mae=e0,routes={})
            for name,fn in (("wsola",edit_local_timing),("atempo",atempo_local)):
                try:y,q=fn(x,s,d,a,b,explicit_dev=True)
                except (ValueError,RuntimeError) as e:row["routes"][name]=dict(state="ABSTAIN_RENDER",reason=str(e));continue
                if len(y)!=len(x) or not np.array_equal(y[:a],x[:a]) or not np.array_equal(y[b:],x[b:]) or y[a]!=x[a] or y[b-1]!=x[b-1]:raise ValueError("geometry")
                yp=dict(pitch(y,model));common=[j for j,t in enumerate(ticks) if yp.get(t,0)>0]
                pe=float(np.median(abs(1200*np.log2(np.array([yp[ticks[j]] for j in common])/ref[common])))) if common else None
                e1=float(np.mean(abs(np.array([rms(y,t*3) for t in ticks])-target)))
                path=out/f"{i:03d}-{name}.wav";wavfile.write(path,48000,y);rate,check=wavfile.read(path)
                if rate!=48000 or not np.array_equal(check,y):raise ValueError("readback")
                row["routes"][name]=dict(state="RENDERED_DEV",receipt=q,log_rms_mae=e1,relative_reduction=1-e1/e0 if e0>0 else None,paired_frames=len(common),median_mapped_pitch_error_cents=pe,gate_pass=bool(e0>0 and e1<=.8*e0 and len(common)==len(ticks) and pe is not None and pe<=25),wav_sha256=sha(path.read_bytes()),wav_bytes=path.stat().st_size)
            rows.append(row)
        result=dict(format="audio-kg-r4-expanded-timing-baseline-dev/1",scope="EXPANDED_SAME_CORPUS_DEV_MANUAL_SOURCE_ANCHOR_ONLY",rows=rows,wall_seconds=time.monotonic()-begin,gpu=False,provider_calls=0,production_adoption=False,acceptedClaims=0)
        b=json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode();(out/"result.json").write_bytes(b);print("RESULT",sha(b),len(b),b.decode(),flush=True)
    except BaseException:shutil.rmtree(out);raise
if __name__=="__main__":main(*(pathlib.Path(x) for x in sys.argv[1:3]))
