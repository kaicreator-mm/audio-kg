"""Known-answer pitch step boundaries; gaps and same-pitch rearticulation separate."""
import numpy as np
from .vocal_note_segments import segment

def counts(truth,pred,tol=512):
    # Ordered one-dimensional maximum-cardinality matching.
    i=j=tp=0
    while i<len(truth) and j<len(pred):
        if abs(truth[i]-pred[j])<=tol:i+=1;j+=1;tp+=1
        elif pred[j]<truth[i]-tol:j+=1
        else:i+=1
    return {"tp":tp,"reference":len(truth),"predicted":len(pred)}

def run():
    rng=np.random.default_rng(37611);out=[]
    for kind in ("steady","step","short_step","vibrato","glide","same_pitch_rearticulation","gap"):
        for noise in (0,5,15):
            for rep in (0,1):
                n=100;t=np.arange(n)*.016;c=np.zeros(n);truth=[];missing=[]
                if kind=="step":c[50:]+=200;truth=[50*256]
                if kind=="short_step":c[45:51]+=200;truth=[45*256,51*256]
                if kind=="vibrato":c=90*np.sin(2*np.pi*5.5*t+rep)
                if kind=="glide":c=np.linspace(0,600,n)
                if kind=="same_pitch_rearticulation":truth=[50*256] # no acoustic onset evidence in F0-only input
                if kind=="gap":missing=list(range(45,55))
                c+=rng.normal(0,noise,n)
                rows=[(i*256,0. if i in missing else float(440*2**(h/1200))) for i,h in enumerate(c)]
                routes={}
                for name in ("rounded","robust"):
                    seg=segment(rows,name)
                    assert sum(s["frames"] for s in seg)==n-len(missing)
                    pred=[s["start_sample"] for a,s in zip(seg,seg[1:]) if s["start_sample"]==a["last_sample"]+256]
                    routes[name]=counts(truth,pred)
                out.append({"kind":kind,"noise_cents":noise,"rep":rep,"routes":routes})
    return out
