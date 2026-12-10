"""Waveform controls with known generated F0 for composition (not F0 inference evaluation)."""
import numpy as np
from .vocal_acoustic_onset import detect,compose
from .evaluate_vocal_r3_note_segments import counts

def run():
    rng=np.random.default_rng(37612);t=np.arange(25600)/16000;rows=[]
    for kind in ("steady","vibrato","glide","step","reattack","smooth_transition_reattack","gap"):
        for snr in (None,20,5):
            for rep in (0,1):
                c=np.zeros(len(t));env=np.ones(len(t));truth=[]
                if kind=="vibrato":c=90*np.sin(2*np.pi*5.5*t+rep)
                if kind=="glide":c=400*t
                if kind=="step":c[t>=.8]=200;truth=[12800]
                if kind=="smooth_transition_reattack":c=200*np.clip((t-.72)/.16,0,1);truth=[12800]
                if kind=="reattack":truth=[12800]
                if kind in ("reattack","smooth_transition_reattack"):
                    env=np.where((t>=.72)&(t<.8),.08,1.)
                if kind=="gap":env[(t>=.72)&(t<.88)]=0
                f=220*2**(c/1200);phase=2*np.pi*np.cumsum(f)/16000
                x=env*sum(np.sin(k*phase+rep)/k for k in range(1,7))
                if snr is not None:
                    n=rng.normal(size=len(t));x+=n*np.linalg.norm(x)/np.linalg.norm(n)*10**(-snr/20)
                known=[(i,float(f[i]) if env[i]>0 else 0.) for i in range(0,len(t),256)]
                o=detect(x);q=compose(known,o)
                assert sum(z["frames"] for z in q["regions"])==sum(h>0 for _,h in known)
                routes={k:counts(truth,q[k+"_boundaries"],1024) for k in ("pitch","onset","union")}
                rows.append({"kind":kind,"snr_db":snr,"rep":rep,"routes":routes,"acoustic_candidates":len(o),"rejected_onsets":q["rejected_onsets"]})
    return rows
