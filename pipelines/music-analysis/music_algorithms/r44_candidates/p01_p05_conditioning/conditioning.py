"""Bounded offline conditioning/diagnostic candidates; not registered ACUs."""
from dataclasses import dataclass
from math import gcd
from functools import reduce
import numpy as np
from scipy import fft, signal
SR=48000
@dataclass(frozen=True)
class Result:
    audio: np.ndarray
    status: str
    reason: str
    detail: dict

def audio(x):
    if not isinstance(x,np.ndarray) or x.dtype!=np.float32 or x.ndim!=1 or not 12000<=len(x)<=480000 or not np.isfinite(x).all() or np.max(np.abs(x))>1:
        raise ValueError('normalized finite mono float32 48k, .25–10s')
    return x

def num(v,lo,hi):
    if isinstance(v,(bool,np.bool_)) or not isinstance(v,(int,float,np.integer,np.floating)) or not np.isfinite(v) or not lo<=v<=hi: raise ValueError('parameter range')
    return float(v)

def unchanged(x,status,reason,**detail): return Result(x.copy(),status,reason,detail)
def finish(x,y,**detail):
    if y.shape!=x.shape or not np.isfinite(y).all() or np.max(np.abs(y))>1: return unchanged(x,'ABSTAIN','OUTPUT_RANGE',**detail)
    return Result(y.astype(np.float32),'RENDERED','OK',detail)

def harmonic_sieve(x, candidates):
    """Stationary explicit F0 hypothesis scorer; missing fundamental supported only
    with >=2 detectable coprime partial indices. No pitch correction or note inference.
    """
    x=audio(x); c=np.array([num(v,80,600) for v in candidates]);
    if not 1<=len(c)<=32 or len(np.unique(c))!=len(c): raise ValueError('candidate set')
    if np.sqrt(np.mean(x.astype(float)**2))<1e-4: return unchanged(x,'ABSTAIN','LOW_ENERGY')
    z=np.abs(fft.rfft(x.astype(float)*signal.windows.hann(len(x),sym=False))); f=fft.rfftfreq(len(x),1/SR)
    ids=signal.find_peaks(z)[0]; ids=ids[(f[ids]>=80)&(f[ids]<=7200)&(z[ids]>=.06*z.max())]
    if len(ids)<2: return unchanged(x,'ABSTAIN','INSUFFICIENT_PARTIALS')
    w=z[ids]**2; rows=[]
    for v in c:
        h=np.rint(f[ids]/v).astype(int); ok=(h>=1)&(h<=12)&(np.abs(f[ids]-h*v)<=max(2*SR/len(x),v*.012))
        if ok.sum()>=2 and reduce(gcd,h[ok].tolist())==1:
            rows.append((float(w[ok].sum()/w.sum()),float(v),h[ok].tolist()))
    rows.sort(reverse=True)
    if not rows or rows[0][0]<.9 or (len(rows)>1 and rows[0][0]-rows[1][0]<.05): return unchanged(x,'ABSTAIN','AMBIGUOUS',scores=rows)
    return unchanged(x,'OBSERVED','EXPLICIT_HYPOTHESIS',f0_hz=rows[0][1],partials=rows[0][2],coverage=rows[0][0])

def gcc_align(x,reference,max_delay=480,min_confidence=4.):
    """GCC-PHAT integer delay estimate, then zero-padded alignment (no wrap).
    Positive lag means input is late. Reject weak/ambiguous correlation.
    """
    x=audio(x); ref=audio(reference); max_delay=int(num(max_delay,1,2400)); min_confidence=num(min_confidence,2,20)
    if ref.shape!=x.shape: raise ValueError('reference geometry')
    a=x.astype(float); b=ref.astype(float)
    if min(np.std(a),np.std(b))<1e-4: return unchanged(x,'ABSTAIN','LOW_ENERGY')
    n=fft.next_fast_len(2*len(x)-1); A=fft.rfft(a-a.mean(),n); B=fft.rfft(b-b.mean(),n); cross=A*B.conj(); m=np.abs(cross)
    c=fft.irfft(cross/np.maximum(m,m.max()*1e-5+1e-30),n); scores=np.r_[c[-max_delay:],c[:max_delay+1]]
    i=int(np.argmax(np.abs(scores))); lag=i-max_delay; peak=abs(scores[i]); mask=np.ones(len(scores),bool); mask[max(0,i-2):i+3]=False
    confidence=float(peak/(np.max(np.abs(scores[mask]))+1e-30)) if mask.any() else 0.
    if confidence<min_confidence or scores[i]<.05 or abs(lag)==max_delay: return unchanged(x,'ABSTAIN','AMBIGUOUS_OR_BOUNDARY',confidence=confidence,lag=lag)
    if lag==0: return unchanged(x,'IDENTITY','ALIGNED',lag=0,confidence=confidence)
    y=np.zeros_like(x)
    if lag>0: y[:-lag]=x[lag:]
    else: y[-lag:]=x[:lag]
    return finish(x,y,lag=lag,confidence=confidence)

def gated_rms(x,target_db=-20.,gate_db=-45.,max_gain_db=12.):
    """Uniform gain computed from active 20ms nonoverlapping blocks; not LUFS.
    Full-span sample peak guard caps boost, no clipping or dynamics shaping.
    """
    x=audio(x); target_db=num(target_db,-40,-6); gate_db=num(gate_db,-80,-20); max_gain_db=num(max_gain_db,0,24)
    if gate_db>=target_db: raise ValueError('gate must be below target')
    z=x.astype(float); frames=z[:len(z)//960*960].reshape(-1,960); power=np.mean(frames*frames,axis=1); active=power>=10**(gate_db/10)
    if not active.any(): return unchanged(x,'ABSTAIN','NO_ACTIVE_BLOCKS')
    level=10*np.log10(np.mean(power[active])); gain=min(max_gain_db,max(-max_gain_db,target_db-level),-20*np.log10(max(np.max(np.abs(z)),1e-30)))
    detail=dict(active_blocks=int(active.sum()),input_db=float(level),gain_db=float(gain),ignored_tail=len(z)%960)
    if abs(gain)<1e-7: return unchanged(x,'IDENTITY','NEUTRAL',**detail)
    return finish(x,z*10**(gain/20),**detail)

def dc_block(x,cutoff_hz=5.):
    """One-pole causal DC blocker initialized from first sample.
    Not a general rumble remover; near-DC wanted signal also attenuated.
    """
    x=audio(x); cutoff_hz=num(cutoff_hz,1,20); r=np.exp(-2*np.pi*cutoff_hz/SR); z=x.astype(float)
    # y[n] = x[n]-x[n-1]+r*y[n-1]; initial y[0]=0.
    y=signal.lfilter([1.,-1.],[1.,-r],z,zi=[-z[0]])[0]
    return finish(x,y,cutoff_hz=cutoff_hz)

def transitions(z):
    ids=np.flatnonzero(z[1:]!=z[:-1])+1
    if z[0]: ids=np.r_[0,ids]
    if z[-1]: ids=np.r_[ids,len(z)]
    return ids

def dropout_runs(x,min_frames=48,max_frames=4800):
    """Exact-zero internal run witness, not a dropout classifier; intentional
    digital silence is indistinguishable. No edit authority.
    """
    x=audio(x); min_frames=int(num(min_frames,2,4800)); max_frames=int(num(max_frames,min_frames,24000)); z=x==0
    e=transitions(z); spans=[(int(a),int(b)) for a,b in zip(e[::2],e[1::2]) if a>0 and b<len(x) and min_frames<=b-a<=max_frames]
    return unchanged(x,'OBSERVED','ZERO_RUN_EVIDENCE',spans=spans)
