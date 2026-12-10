"""Fixed synthetic reference-conditioned F07 actual comparisons.
Evaluator analytic envelope is separate from provided reference waveform.
"""
import json,os,time,resource,unittest
from pathlib import Path
import numpy as np
from . import vocal_harmonic_envelope_f07 as m
CLAIM="F07:claim:7600836090";A=24000;B=72000
def env(f):
    f=np.asarray(f);return -.8*np.log(1+f/500)+.30*np.exp(-.5*((f-1200)/450)**2)+.22*np.exp(-.5*((f-2700)/600)**2)
def distort(f,row):
    if row in (3,5):return (-2.2*np.exp(-.5*((f-1200)/550)**2)+np.exp(-.5*((f-2700)/700)**2))*np.log(10)/20
    if row==4:return (-2.5*np.exp(-.5*((f-2700)/700)**2)+np.exp(-.5*((f-1200)/550)**2))*np.log(10)/20
    return np.zeros_like(f)
def synth(f0,phase,row):
    t=np.arange(96000)/48000;f=f0*np.arange(1,5000//f0+1);a=.08*np.exp(env(f)+distort(f,row))
    return sum(v*np.cos(2*np.pi*k*t+phase*j) for j,(k,v) in enumerate(zip(f,a),1)).astype("<f4")
def fixture(i):
    if i<=2:
        x=synth(200,.11,0);return x,x.copy(),200,200
    if i==6:
        rng=np.random.default_rng(42607);return rng.normal(0,.02,96000).astype("<f4"),rng.normal(0,.02,96000).astype("<f4"),None,None
    rf,sf={3:(200,220),4:(180,240),5:(400,520)}[i]
    return synth(sf,.11,i),synth(rf,.17,0),sf,rf
def score(x,y,sf,i,warp=False):
    ok=np.array_equal(x[:A],y[:A]) and np.array_equal(x[B:],y[B:]) and x[A]==y[A] and x[B-1]==y[B-1] and len(y)==len(x)
    assert ok and np.isfinite(y).all() and np.max(abs(y))<=1
    out=dict(outside_exact=True,frames_exact=True,identity=bool(np.array_equal(x,y)))
    if sf is None:return out
    f=sf*np.arange(1,5000//sf+1);t=np.arange(28800,67200)/48000
    def amps(v):return np.array([2*abs(np.mean(v[28800:67200].astype(float)*np.exp(-2j*np.pi*k*t))) for k in f])
    target=.08*np.exp(env(f))
    if warp:
        # Separate analytic warp target inside common support; outside remains source.
        target=amps(x);lo=max(sf,200);hi=min(f[-1],5000)
        selected=(f>=lo)&(f<=hi)&(f/1.1>=lo)&(f/1.1<=hi)
        target[selected]*=np.exp(env(f[selected]/1.1)+distort(f[selected]/1.1,i)-env(f[selected])-distort(f[selected],i))
    b=20*np.log10(amps(x)/target);a=20*np.log10(amps(y)/target)
    eb=float(np.sqrt(np.mean(b*b)));ea=float(np.sqrt(np.mean(a*a)))
    out.update(harmonic_hz=f.tolist(),before_error_db=eb,after_error_db=ea,reduction_percent=100*(1-ea/max(eb,1e-12)) if eb>1e-5 else None,
        before_per_harmonic_db=b.tolist(),after_per_harmonic_db=a.tolist())
    # Independent output carrier F0 from direct interpolated spectrum on a long interior, not candidate f0().
    def fundamental(v):
        w=v[28800:67200].astype(float)*np.hanning(38400);z=abs(np.fft.rfft(w));freq=np.fft.rfftfreq(len(w),1/48000)
        k=int(np.argmax(z[(freq>=80)&(freq<=600)])+np.flatnonzero(freq>=80)[0])
        a,b,c=np.log(np.maximum(z[k-1:k+2],1e-20));return (k+.5*(a-c)/(a-2*b+c))*48000/len(w)
    out["evaluator_f0_abs_change_cents"]=float(abs(1200*np.log2(fundamental(y)/fundamental(x))))
    return out
def timed(x,r,route,ratio=1):
    q=m.binding(x,r,A,B,route,ratio,CLAIM) if route else None
    st=time.monotonic();c=time.process_time()
    y,rec=m.run(x,r if route else None,A if route else None,B if route else None,route,ratio,authority_ref=CLAIM,authorize=lambda v:v==q)
    wall=time.monotonic()-st;cpu=time.process_time()-c;rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
    assert wall<=60 and rss<=1073741824 and rec["source_sha256"]==m.sha(x) and rec["output_sha256"]==m.sha(y)
    return y,dict(receipt=rec,wall_seconds=wall,cpu_seconds=cpu,peak_rss_bytes=rss,rtf=wall/(len(x)/48000))
def panel():
    rows=[];distinct=0;benefit=0
    for i in range(1,7):
        x,r,sf,rf=fixture(i);h=m.sha(x);rh=m.sha(r);routes={}
        for route in [None,"EXACT_X41","FULL_BIN","HARMONIC"]:
            if i==1 and route is not None:continue
            y,q=timed(x,r,route);q["score"]=score(x,y,sf,i);routes[route or "NO_CHANGE"]=q
            assert m.sha(x)==h and m.sha(r)==rh
            if i<=2:assert np.array_equal(x,y)
        if i>=3:
            c=routes["HARMONIC"];f=routes["FULL_BIN"];z=routes["EXACT_X41"]
            if c["receipt"]["state"]=="RENDERED":
                assert c["receipt"]["max_gain_db"]<=3.000001 and c["receipt"]["phase_residual_rad"]<1e-12 and c["score"]["evaluator_f0_abs_change_cents"]<=15
                if c["receipt"]["output_sha256"]!=f["receipt"]["output_sha256"] and c["receipt"]["output_sha256"]!=z["receipt"]["output_sha256"] and c["receipt"].get("applied_gain_sha256")!=f["receipt"].get("applied_gain_sha256"):distinct+=1
                if c["score"]["reduction_percent"]>=10:benefit+=1
        if i==6:assert routes["HARMONIC"]["receipt"]["state"]=="ABSTAIN" and routes["HARMONIC"]["score"]["identity"]
        rows.append(dict(id=i,role=["CLEAN_NO_REQUEST","CLEAN_IDENTITY","POSITIVE_A","POSITIVE_B","ADVERSE_HIGH_F0","ADVERSE_UNVOICED"][i-1],source_sha256=h,reference_sha256=rh,source_f0_truth=sf,reference_f0_truth=rf,routes=routes))
    x,r,sf,rf=fixture(3);y,w=timed(x,r,"WARP",1.1);w["score"]=score(x,y,sf,3,True)
    assert w["receipt"]["state"]=="RENDERED" and w["receipt"]["ratio"]==1.1 and w["score"]["evaluator_f0_abs_change_cents"]<=15
    summary=dict(distinct=distinct,benefit=benefit,rows=[[q["id"],{k:[v["receipt"]["state"],v["score"].get("before_error_db"),v["score"].get("after_error_db"),v["score"].get("reduction_percent")] for k,v in q["routes"].items()}] for q in rows],warp=[w["receipt"]["state"],w["score"]["before_error_db"],w["score"]["after_error_db"]])
    print("F07_PANEL",json.dumps(summary),flush=True)
    assert distinct>0 and benefit>0
    return dict(format="audio-kg-r42-f07-t3/1",scope=m.SCOPE,pack="#414@7600822581",claim="#414@7600836090",method="F07-M01",rows=rows,method_specific_distinct=distinct,paired_benefit_rows=benefit,
        separate_commanded_warp=w,warp_counts_as_restoration=False,reference_is_withheld_truth=False,independent_formant_phoneme_identity="NOT_ASSESSED",blind_route="HOLD_NOT_SELECTED",
        T3="ACTUAL_SYNTHETIC",T4="NOT_RUN",T5="NOT_QUALIFIED",production_adoption=False,author_reproduction=False,source_free=True,numpy=np.__version__,scipy=__import__("scipy").__version__)
class Tests(unittest.TestCase):
    def test_actual(self):
        q=panel()
        if os.environ.get("F07_EVIDENCE"):Path(os.environ["F07_EVIDENCE"]).write_text(json.dumps(q,sort_keys=True,indent=2,allow_nan=False)+"\n")
    def test_authority_geometry(self):
        x,r,*_=fixture(3);q=m.binding(x,r,A,B,"HARMONIC",1,CLAIM)
        for f in [None,lambda _:False,lambda _:1,lambda _:(_ for _ in ()).throw(RuntimeError()),lambda v:v=={**q,"reference_sha256":"0"*64},lambda v:v=={**q,"resources":{**q["resources"],"gpu_bytes":1}}]:
            with self.assertRaises(ValueError):m.run(x,r,A,B,"HARMONIC",authority_ref=CLAIM,authorize=f)
        for ref,a,b,route,ratio in [(r[:-1],A,B,"HARMONIC",1),(r,A,A+20,"HARMONIC",1),(r,A,B,"HARMONIC",1.1),(r,A,B,"WARP",1),(r,A,B,"BLIND",1),(r,True,B,"HARMONIC",1)]:
            with self.assertRaises(ValueError):m.run(x,ref,a,b,route,ratio,authority_ref=CLAIM,authorize=lambda _:True)
        for bad in [x.astype(float),np.full(len(x),np.nan,dtype="<f4"),np.full(len(x),1.1,dtype="<f4")]:
            with self.assertRaises(ValueError):m.run(bad)
        with self.assertRaises(ValueError):m.run(x,r)
        y,rr=m.run(x);self.assertTrue(np.array_equal(x,y));self.assertIsNot(y,x);self.assertEqual(rr["state"],"NOT_RUN")
if __name__=="__main__":unittest.main(verbosity=2)
