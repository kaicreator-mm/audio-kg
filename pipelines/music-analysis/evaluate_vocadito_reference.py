"""Independent F0 and two-annotator note evaluation; fixed first <=12s.
Hop-cell note intervals are candidates, not calibrated event boundaries.
"""
import hashlib,json,math,sys,time,wave
from pathlib import Path
import numpy as np
from scipy.optimize import linear_sum_assignment
from music_algorithms import resampling,vocal_frames,vocal_contour
IDS=(1,15,30)
def notescore(pred,ref):
    # One-to-one maximal cardinality via zero/one cost assignment. Match
    # pitch within 50 cents and onset within 50ms; optional standard offset.
    out={'predicted':len(pred),'reference':len(ref)}
    for mode in ('onset_pitch','onset_pitch_offset'):
        valid=np.zeros((len(pred),len(ref)),dtype=bool)
        for i,(a,b,hz) in enumerate(pred):
            for j,(t,f,d) in enumerate(ref):
                valid[i,j]=(abs(a-t)<=.05 and abs(1200*math.log2(hz/f))<=50 and (mode=='onset_pitch' or abs(b-(t+d))<=max(.05,.2*d)))
        rows,cols=linear_sum_assignment(~valid)
        m=int(valid[rows,cols].sum());out[mode]=dict(matched=m,f1=2*m/(len(pred)+len(ref)) if len(pred)+len(ref) else None)
    return out

def evaluate(root,id,pins):
    t0=time.monotonic()
    def path(name):
        p=root/name
        if hashlib.sha256(p.read_bytes()).hexdigest()!=pins[name]:raise ValueError('input pin mismatch')
        return p
    with wave.open(str(path(f'Audio/vocadito_{id}.wav')),'rb') as w:
        if (w.getnchannels(),w.getsampwidth(),w.getframerate())!=(1,2,44100):raise ValueError('geometry')
        duration=w.getnframes()/44100;seconds=min(12,int(duration))
        if seconds<4:raise ValueError('short source')
        q=np.frombuffer(w.readframes(seconds*44100),dtype='<i2')
    x=q.astype('<f4')[:,None]/32768
    rms=float(np.sqrt(np.mean(x.astype('float64')**2)))
    if rms<=1/32768 or len(np.unique(q))<256:raise ValueError('non-musical fixture')
    f=np.loadtxt(path(f'Annotations/F0/vocadito_{id}_f0.csv'),delimiter=',')
    if f.ndim!=2 or f.shape[1]!=2 or not np.isfinite(f).all() or not np.all(np.diff(f[:,0])>0) or f[-1,0]<seconds-.01 or np.any(f[:,1]<0):raise ValueError('F0 annotation geometry')
    pcm,_=resampling.resample_pcm(x,44100,16000)
    rows,desc,pv,dv=vocal_frames.observe(pcm,16000,minimum_rms=1/32768)
    n=vocal_contour.summarize(rows)['notes']
    counts=dict(voiced=0,unvoiced=0,detected=0,within_50=0,false_voiced=0,unscored=0,octave_error=0);obs=[];errors=[]
    for row in rows:
        for fr in row['frames']:
            t=(fr['start_frame']+fr['end_frame'])/32000;k=int(np.argmin(abs(f[:,0]-t)));hz=fr['f0_hz'];ref=float(f[k,1]);e=None
            if abs(f[k,0]-t)>.01:counts['unscored']+=1;continue
            if ref>0:
                counts['voiced']+=1
                if hz is not None:
                    counts['detected']+=1;e=abs(1200*math.log2(hz/ref));errors.append(e);counts['within_50']+=int(e<=50);counts['octave_error']+=int(abs(e-1200)<=50)
            else:
                counts['unvoiced']+=1;counts['false_voiced']+=int(hz is not None)
            obs.append(dict(t=t,ref=ref,hz=hz,error_cents=e))
    pred=[];excluded_pred=0
    for z in n:
        a,b=[v/16000 for v in z['interval']]
        if b>seconds:excluded_pred+=1;continue
        pred.append((a,b,440*2**((z['midi']-69)/12)))
    metrics={}
    for ann in ('A1','A2'):
        data=np.loadtxt(path(f'Annotations/Notes/vocadito_{id}_notes{ann}.csv'),delimiter=',',ndmin=2)
        if data.shape[1]!=3 or not np.isfinite(data).all() or np.any(data[:,1:]<=0):raise ValueError('note geometry')
        ref=[(float(t),float(hz),float(d)) for t,hz,d in data if t>=0 and t+d<=seconds]
        metrics[ann]=notescore(pred,ref);metrics[ann]['excluded_reference_crossing']=sum(0<=t<seconds<t+d for t,hz,d in data).item() if hasattr(sum(0<=t<seconds<t+d for t,hz,d in data),'item') else int(sum(0<=t<seconds<t+d for t,hz,d in data))
        metrics[ann]['note_reference']=ref
    return dict(id=id,source_duration=duration,interval=[0,seconds],rms=rms,unique_pcm=len(np.unique(q)),counts=counts,median_abs_cents=float(np.median(errors)) if errors else None,notes=metrics,predicted_note_cells=pred,excluded_pred=excluded_pred,descriptor_windows=int(dv.sum()),wall_seconds=time.monotonic()-t0,observations=obs,acceptedClaims=0)
if __name__=='__main__':
    root=Path(sys.argv[1]);m=json.loads((root/'inputs.json').read_text());pins={v['member']:v['sha256'] for v in m['members']};out=[]
    for id in IDS:
        row=evaluate(root,id,pins);out.append(row);print(json.dumps({**{k:v for k,v in row.items() if k not in ('observations','predicted_note_cells','notes')},'notes':{k:{a:b for a,b in v.items() if a!='note_reference'} for k,v in row['notes'].items()}},allow_nan=False),flush=True)
    (root/'result.json').write_text(json.dumps(dict(format='vocadito-scoped-reference/1',rows=out,acceptedClaims=0),sort_keys=True,allow_nan=False))
