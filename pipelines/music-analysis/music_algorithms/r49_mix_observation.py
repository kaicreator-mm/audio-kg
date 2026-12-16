"""Native stereo deterministic DSP observation, not defect labels or render authority."""
import hashlib, math
import numpy as np

def _db(x): return 20 * math.log10(max(float(x), 1e-15))
def observe(x, rate):
    if type(rate) is not int or rate not in (44100,48000) or not isinstance(x,np.ndarray) or x.dtype != np.dtype('<f4') or x.ndim!=2 or x.shape[1]!=2 or not rate<=len(x)<=300*rate or not np.isfinite(x).all():
        raise ValueError('NATIVE_STEREO_GEOMETRY')
    n=len(x); block=rate; rows=[]; over=[]; jumps=[]; rails=[]; prev=None; last_tail=None
    # Exact native, nonoverlapping intervals; boundary second differences counted once.
    for a in range(0,n,block):
        b=min(n,a+block); y=x[a:b].astype(np.float64); rms=np.sqrt(np.mean(y*y,axis=0)); dc=np.mean(y,axis=0)
        count=np.count_nonzero(np.abs(y)>1,axis=0)
        for ch in (0,1):
            if count[ch]:
                k=np.flatnonzero(np.abs(y[:,ch])>1)
                over.append(dict(channel=ch,range=[a,b],count=int(count[ch]),first=a+int(k[0]),last=a+int(k[-1]),peak_dbfs=_db(np.max(np.abs(y[:,ch])))))
        z=y if last_tail is None else np.concatenate([last_tail,y],axis=0)
        start=a if last_tail is None else a-len(last_tail)
        v=np.abs(np.diff(z,n=2,axis=0)); last_tail=z[-2:].copy()
        # Rank second-difference outliers relative to each block's own scale.
        if len(v):
            for ch in (0,1):
                q=v[:,ch]; med=float(np.median(q)); mad=float(np.median(np.abs(q-med))); k=int(np.argmax(q)); value=float(q[k]); robust=(value-med)/max(1.4826*mad,1e-5)
                if value>=.15 and robust>=20:
                    j=start+k+1; jumps.append(dict(channel=ch,range=[max(0,j-1),min(n,j+2)],second_difference=value,robust_score=robust))
        rows.append(dict(range=[a,b],rms_dbfs=[_db(t) for t in rms],dc=[float(t) for t in dc],dc_to_rms_db=[_db(abs(d)/max(r,1e-15)) for d,r in zip(dc,rms)],peak_dbfs=_db(np.max(np.abs(y)))))
    # Count exact near-constant high-amplitude plateaus globally including boundaries.
    for ch in (0,1):
        y=x[:,ch]; edges=np.flatnonzero((np.abs(np.diff(y))<=1e-5)&(np.abs(y[:-1])>=.8)&(np.signbit(y[:-1])==np.signbit(y[1:])))
        if len(edges):
            groups=np.split(edges,np.flatnonzero(np.diff(edges)>1)+1)
            for z in groups:
                if len(z)>=2: rails.append(dict(channel=ch,range=[int(z[0]),int(z[-1])+2],polarity='POS' if y[z[0]]>0 else 'NEG'))
    jumps.sort(key=lambda z:z['second_difference'],reverse=True)
    active=[r for r in rows if min(r['rms_dbfs'])>-50]
    means=np.mean(x,axis=0,dtype=np.float64); rms=np.sqrt(np.mean(x.astype(np.float64)**2,axis=0));
    return dict(frames=n,rate=rate,channels=2,pcm_sha256=hashlib.sha256(x.tobytes()).hexdigest(),windows=len(rows),sample_peak_dbfs=_db(np.max(np.abs(x))),over_unity_samples=sum(r['count'] for r in over),over_unity_windows=over,plateau_run_count=len(rails),plateau_candidates=rails[:32],second_difference_candidate_count=len(jumps),second_difference_top=jumps[:16],channel_mean=means.tolist(),dc_to_rms_db=[_db(abs(d)/max(r,1e-15)) for d,r in zip(means,rms)],active_dc_same_sign_fraction=[float(np.mean([np.sign(r['dc'][ch])==np.sign(means[ch]) for r in active])) if active and means[ch]!=0 else None for ch in (0,1)],channel_balance_db=_db(rms[0]/max(rms[1],1e-15)),window_rows=rows,interpretation='OBSERVATION_ONLY_NOT_DEFECT_OR_EDITABLE_MASK',execution_authority=False)
