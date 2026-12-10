"""Pitch-conditioned, local harmonic-envelope candidate; no formant/source truth."""
import numpy as np
RATE=16000
SIZE=2048
GRID=np.arange(250.,4001.,250.)

def describe(frames,pitches):
    x=np.asarray(frames,dtype=float);p=np.asarray(pitches,dtype=float)
    if x.ndim!=2 or x.shape[1]!=SIZE or not 1<=len(x)<=8 or p.shape!=(len(x),) or not np.isfinite(x).all() or not np.isfinite(p).all() or not ((65<=p)&(p<=1200)).all():
        raise ValueError('bounded frames and explicit pitch')
    h=np.hanning(SIZE);t=np.arange(SIZE)/RATE;freq=[];values=[];groups=[]
    for i,(frame,f0) in enumerate(zip(x,p)):
        peak=np.max(np.abs(frame))
        if peak<=1e-12:return None
        y=frame/peak;y=(y-y.mean())*h
        f=np.arange(1,int(4000/f0)+1)*f0;f=f[f>=250]
        amp=np.abs(np.exp(-2j*np.pi*f[:,None]*t)@y)*2/h.sum()
        if np.max(amp)<=1e-8:return None
        keep=amp>=np.max(amp)*1e-4
        freq.extend(f[keep]);values.extend(np.log(amp[keep]));groups.extend([i]*int(keep.sum()))
    f=np.asarray(freq);v=np.asarray(values);g=np.asarray(groups)
    if len(f)<3:return None
    # Piecewise linear log-amplitude shape and independent frame gain offsets.
    basis=np.column_stack([np.interp(f,GRID,np.eye(len(GRID))[j]) for j in range(len(GRID))])
    mat=np.column_stack([basis,np.eye(len(x))[g]])
    smooth=np.column_stack([np.diff(np.eye(len(GRID)),n=2,axis=0),np.zeros((len(GRID)-2,len(x)))])
    # Only a convention for the envelope's additive ambiguity, not absolute gain.
    center=np.r_[np.ones(len(GRID))/len(GRID),np.zeros(len(x))][None,:]
    fit=np.linalg.lstsq(np.vstack([mat,.5*smooth,center]),np.r_[v,np.zeros(len(smooth)+1)],rcond=None)[0]
    fs=np.unique(f);support=[]
    for k in GRID:
        lo=fs[fs<=k];hi=fs[fs>=k]
        gap=float(hi[0]-lo[-1]) if len(lo) and len(hi) else None
        support.append({'hz':float(k),'bracket_gap_hz':gap,'state':'BRACKETED' if gap is not None and gap<=300 else 'SPARSE_OR_OUTSIDE'})
    residual=v-mat@fit
    return {'grid_hz':GRID.tolist(),'log_envelope':fit[:len(GRID)].tolist(),'support':support,'harmonic_samples':len(f),'frames':len(x),'pitch_span_hz':float(np.ptp(p)),'fit_rms_log':float(np.sqrt(np.mean(residual**2))),'scope':'CONDITIONAL_SHARED_ENVELOPE_NOT_VERIFIED','source_identity':'NOT_ASSESSED'}
