"""Reference-only comparison, not a calibrated voicing policy.
Fixed candidate gates reuse one pYIN observation; no F0 replacement.
"""
import hashlib,json,math,sys,wave
from pathlib import Path
import numpy as np
from music_algorithms import resampling,vocal_frames,vocal_contour
from evaluate_vocadito_reference import notescore
GATES=('BASE','LOCAL_RMS','LOCAL_CORR','LOCAL_RMS_CORR')
def local_evidence(x,center,hz):
    # Fixed 64ms support centered on the same frame timestamp; compare
    # one-period lag on the local waveform. This is not a new F0 search.
    a=x[center-512:center+512].astype('float64')
    rms=float(np.sqrt(np.mean(a*a)));a-=a.mean()
    lag=int(round(16000/hz));b,c=a[:-lag],a[lag:]
    denom=np.linalg.norm(b)*np.linalg.norm(c)
    corr=float(np.dot(b,c)/denom) if denom>1e-12 else 0.
    return rms,corr

def evaluate(root,id,pins):
    def p(n):
        q=root/n
        if hashlib.sha256(q.read_bytes()).hexdigest()!=pins[n]:raise ValueError('pin mismatch')
        return q
    with wave.open(str(p(f'Audio/vocadito_{id}.wav')),'rb') as w:
        assert (w.getnchannels(),w.getsampwidth(),w.getframerate())==(1,2,44100)
        seconds=min(12,w.getnframes()//44100);q=np.frombuffer(w.readframes(seconds*44100),dtype='<i2')
    x,_=resampling.resample_pcm(q.astype('<f4')[:,None]/32768,44100,16000);rows,_,_,_=vocal_frames.observe(x,16000,minimum_rms=1/32768);x=x[:,0]
    ref=np.loadtxt(p(f'Annotations/F0/vocadito_{id}_f0.csv'),delimiter=',')
    refs={a:[(float(t),float(f),float(d)) for t,f,d in np.loadtxt(p(f'Annotations/Notes/vocadito_{id}_notes{a}.csv'),delimiter=',',ndmin=2) if t>=0 and t+d<=seconds] for a in ('A1','A2')}
    metrics={g:dict(voiced=0,unvoiced=0,detected=0,within50=0,false_voiced=0,unscored=0) for g in GATES}; modified={g:[] for g in GATES};ev=[]
    # Fixed, illustrative engineering controls, not optimized thresholds.
    # RMS is relative to interval RMS, not a singer-loudness threshold.
    floor=.1*float(np.sqrt(np.mean(x.astype('float64')**2)))
    for row in rows:
        frames={g:[] for g in GATES}
        for f in row['frames']:
            c=(f['start_frame']+f['end_frame'])//2;t=c/16000;k=int(np.argmin(abs(ref[:,0]-t)));hz=f['f0_hz'];r=float(ref[k,1]);rms,corr=local_evidence(x,c,hz) if hz is not None else (None,None)
            ok={g:hz is not None and (g not in ('LOCAL_RMS','LOCAL_RMS_CORR') or rms>=floor) and (g not in ('LOCAL_CORR','LOCAL_RMS_CORR') or corr>=.6) for g in GATES}
            ev.append(dict(time=t,reference_hz=r,reference_distance=float(abs(ref[k,0]-t)),candidate_hz=hz,local_rms=rms,local_corr=corr))
            for g,v in ok.items():
                z=dict(f);z.update(valid=bool(v),f0_hz=hz if v else None);frames[g].append(z);m=metrics[g]
                if abs(ref[k,0]-t)>.01:m['unscored']+=1;continue
                if r>0:
                    m['voiced']+=1;m['detected']+=int(v);m['within50']+=int(v and abs(1200*math.log2(hz/r))<=50)
                else:m['unvoiced']+=1;m['false_voiced']+=int(v)
        for g in GATES:modified[g].append(dict(row,frames=frames[g]))
    for g in GATES:
        # This evaluates frame/contour consumption only. Window metadata,
        # descriptor and mask rebuilding are intentionally out of scope.
        pred=[(n['interval'][0]/16000,n['interval'][1]/16000,440*2**((n['midi']-69)/12)) for n in vocal_contour.summarize(modified[g])['notes']];metrics[g]['notes']={a:notescore(pred,ref) for a,ref in refs.items()}
    return dict(id=id,seconds=seconds,scope='DEVELOPMENT' if id==30 else 'OTHER_RECORDING_FIXED_SCOPE',relative_rms_floor=floor,metrics=metrics,observations=ev,acceptedClaims=0)
if __name__=='__main__':
    root=Path(sys.argv[1]);m=json.loads((root/'inputs.json').read_text());pins={v['member']:v['sha256'] for v in m['members']};out=[]
    for id in map(int,sys.argv[2:]):
        row=evaluate(root,id,pins);out.append(row);print(json.dumps({k:v for k,v in row.items() if k!='observations'},allow_nan=False),flush=True)
    (root/'voicing_comparison.json').write_text(json.dumps(dict(format='vocadito-voicing-comparison/1',rows=out,acceptedClaims=0),sort_keys=True,allow_nan=False))
