import json,os,time,resource,unittest
import numpy as np
from scipy.signal import hilbert
from . import vocal_pitch_l1 as m
CLAIM="B01:claim:7602923352"
SUP=[24000,72000]
ROWS=[("clean_default",0,"NONE",False),("clean_explicit",0,"NONE",True),("positive_up",50,"NONE",True),("positive_down",-50,"NONE",True),("vibrato",50,"VIBRATO",True),("glide",-50,"GLIDE",True)]
def fixture(i):
    name,c,kind,req=ROWS[i];t=np.arange(96000)/48000
    v=np.zeros(len(t))
    if kind=="VIBRATO":v=20*np.sin(2*np.pi*5*t)
    if kind=="GLIDE":v=60*(t-1)
    ref=220*2**(v/1200);f=ref*2**(c/1200)
    x=(.25*np.cos(2*np.pi*np.cumsum(f)/48000)).astype("<f4")
    if kind=="GLIDE":
        rng=np.random.default_rng(42201);x[18000:18512]+=(.04*rng.normal(size=512)*np.hanning(512)).astype("<f4")
    return x,ref
def score(x,y,ref,c):
    a,b=SUP;k=np.arange(a+9600,b-9600,480)
    def f(z):
        ph=np.unwrap(np.angle(hilbert(z[a:b].astype(float))))/(2*np.pi);u=k-a
        return (ph[u+480]-ph[u-480])*50
    z,g=f(x),f(y);truth=np.array([np.mean(ref[j-479:j+481]) for j in k])
    before=1200*np.log2(z/truth);after=1200*np.log2(g/truth)
    err=1200*np.log2(g/z)+c
    ctr=lambda e:float(np.sqrt(np.mean((e-np.median(e))**2)))
    return dict(shift_median_abs_cents=float(np.median(abs(err))),shift_p95_abs_cents=float(np.percentile(abs(err),95)),before_center_error_cents=float(np.median(abs(before))),after_center_error_cents=float(np.median(abs(after))),before_contour_rmse=ctr(before),after_contour_rmse=ctr(after),contour_delta=ctr(after)-ctr(before),direct_contour_change=ctr(1200*np.log2(g/z)),outside_exact=bool(np.array_equal(x[:a],y[:a]) and np.array_equal(x[b:],y[b:])),frames_exact=len(x)==len(y))
def panel():
    rows=[]
    for i,(name,c,kind,req) in enumerate(ROWS):
        x,ref=fixture(i);inp=m.sha(x);row=dict(id=name,input_sha256=inp,injected_offset=c,truth_sha256=m.sha(ref),units={})
        for cap in m.CAPS:
            value=-c if cap.endswith("shift") else 220.
            routes={}
            for route in ("BYPASS","BASELINE","CANDIDATE"):
                q=m.binding(x,cap,SUP,value,[],CLAIM,guard=route!="BASELINE")
                start=time.monotonic()
                y,r=m.render(x,cap,SUP if req and route!="BYPASS" else None,value,authority_ref=CLAIM,authorize=lambda a:a==q,guard=route!="BASELINE")
                s=score(x,y,ref,c)
                assert s["outside_exact"] and s["frames_exact"] and m.sha(x)==inp
                routes[route]=dict(receipt=r,score=s,rtf=(time.monotonic()-start)/2)
            row["units"][cap]=routes
        rows.append(row)
    return rows
class Tests(unittest.TestCase):
    def test_panel(self):
        rows=panel()
        for row in rows[:2]:
            for routes in row["units"].values():self.assertEqual(routes["CANDIDATE"]["receipt"]["output_sha256"],row["input_sha256"])
        for cap in m.CAPS:
            self.assertTrue(any(row["units"][cap]["CANDIDATE"]["receipt"]["state"]=="RENDERED" for row in rows[2:4]),cap)
        for row in rows:
            for cap,routes in row["units"].items():
                s=routes["CANDIDATE"]["score"];r=routes["CANDIDATE"]["receipt"]
                if r["state"]=="RENDERED":
                    self.assertLessEqual(s["shift_median_abs_cents"],15)
                    self.assertLessEqual(s["shift_p95_abs_cents"],35)
                    if not cap.endswith("shift"):self.assertLessEqual(s["after_center_error_cents"],12)
                    if cap.endswith("expression"):self.assertLessEqual(s["direct_contour_change"],.5)
                elif r["state"].startswith("ABSTAIN"):self.assertEqual(r["output_sha256"],row["input_sha256"])
        if os.environ.get("B01_EVIDENCE"):
            with open(os.environ["B01_EVIDENCE"],"w") as f:json.dump(dict(scope=m.SCOPE,rows=rows,rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,numpy=np.__version__),f,indent=2,sort_keys=True,allow_nan=False)
    def test_guards(self):
        x,_=fixture(5);cap="vocal.pitch.expression";q=m.binding(x,cap,SUP,220.,[[40000,41000]],CLAIM)
        y,r=m.render(x,cap,SUP,220.,protected=[[40000,41000]],authority_ref=CLAIM,authorize=lambda a:a==q)
        self.assertEqual(r["state"],"ABSTAIN_PROTECTED");self.assertTrue(np.array_equal(x,y))
        q=m.binding(x,cap,SUP,None,[],CLAIM)
        self.assertEqual(m.render(x,cap,SUP,None,authority_ref=CLAIM,authorize=lambda a:a==q)[1]["state"],"ABSTAIN_TARGET_REQUIRED")
        with self.assertRaises(ValueError):m.render(x,cap,SUP,None,authority_ref=CLAIM,authorize=lambda a:a==q,guard=False)
        for f in (None,lambda _:False,lambda _:1,lambda a:a=={**q,"pcm_sha256":"0"*64},lambda a:a=={**q,"resources":{**q["resources"],"gpu_bytes":1}}):
            with self.assertRaises(ValueError):m.render(x,cap,SUP,None,authority_ref=CLAIM,authorize=f)
        z=np.zeros_like(x);q=m.binding(z,cap,SUP,220.,[],CLAIM)
        self.assertEqual(m.render(z,cap,SUP,220.,authority_ref=CLAIM,authorize=lambda a:a==q)[1]["state"],"ABSTAIN_UNVOICED")
        with self.assertRaises(ValueError):m.render(x,"vocal.pitch.shift",SUP,25,authority_ref=CLAIM,authorize=lambda _:True)

