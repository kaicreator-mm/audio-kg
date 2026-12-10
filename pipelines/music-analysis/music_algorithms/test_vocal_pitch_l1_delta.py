import json,os,time,resource,unittest
import numpy as np
from scipy.signal import hilbert
from . import vocal_pitch_l1_delta as m
from . import vocal_pitch_l1 as old
CLAIM="B01:claim:7603418615"
SUP=[24000,72000]
ROWS=[("clean_default",0,"NONE",False),("clean_explicit",0,"NONE",True),("positive_up",50,"NONE",True),("positive_down",-50,"NONE",True),("vibrato",50,"VIBRATO",True),("glide",-50,"GLIDE",True)]
def fixture(i,local):
    _,c,kind,_=ROWS[i];t=np.arange(96000)/48000
    v=np.zeros(len(t))
    if kind=="VIBRATO":v=28*np.sin(2*np.pi*4.5*t)
    if kind=="GLIDE":v=72*(t-1)
    ref=205*2**(v/1200);f=ref*2**(c/1200)
    x=(.25*np.cos(2*np.pi*np.cumsum(f)/48000)).astype("<f4")
    if local and kind=="GLIDE":
        x[:20000]=0;x[76000:]=0
        x[20000:20960]*=np.linspace(0,1,960,dtype=np.float32);x[75040:76000]*=np.linspace(1,0,960,dtype=np.float32)
        rng=np.random.default_rng(42202);x[18000:18512]=(.04*rng.normal(size=512)*np.hanning(512)).astype("<f4")
    else:
        x[:960]*=np.linspace(0,1,960,dtype=np.float32);x[-960:]*=np.linspace(1,0,960,dtype=np.float32)
    return x,ref
def score(x,y,ref,c,local):
    a,b=SUP if local else (0,len(x));k=np.arange(a+9600,b-9600,480) if local else np.arange(24000,72000,480)
    def f(z):
        ph=np.unwrap(np.angle(hilbert(z[a:b].astype(float))))/(2*np.pi);u=k-a
        return (ph[u+480]-ph[u-480])*50
    z,g=f(x),f(y);truth=np.array([np.mean(ref[j-479:j+481]) for j in k])
    before=1200*np.log2(z/truth);after=1200*np.log2(g/truth);err=1200*np.log2(g/z)+c
    ctr=lambda e:float(np.sqrt(np.mean((e-np.median(e))**2)))
    return dict(shift_median_abs_cents=float(np.median(abs(err))),shift_p95_abs_cents=float(np.percentile(abs(err),95)),after_center_error_cents=float(np.median(abs(after))),before_contour_rmse=ctr(before),after_contour_rmse=ctr(after),contour_delta=ctr(after)-ctr(before),direct_contour_change=ctr(1200*np.log2(g/z)),outside_exact=bool(np.array_equal(x[:a],y[:a]) and np.array_equal(x[b:],y[b:])),frames_exact=len(x)==len(y))
def panel():
    rows=[]
    for i,(name,c,kind,req) in enumerate(ROWS):
        row={"id":name,"injected_offset":c,"units":{}}
        for cap in m.CAPS:
            local=cap.endswith("expression");x,ref=fixture(i,local);inp=old.sha(x);sup=SUP if local else [0,len(x)];value=205. if local else -c
            routes={}
            for route in (("BYPASS","BASELINE","PHASE") if local else ("BYPASS","RESAMPLE_ATEMPO","RUBBERBAND")):
                start=time.monotonic()
                if route=="BASELINE":
                    q=old.binding(x,cap,sup,value,[],CLAIM,guard=False)
                    y,r=old.render(x,cap,sup if req else None,value,authority_ref=CLAIM,authorize=lambda a:a==q,guard=False)
                else:
                    actual=("PHASE" if local else "RESAMPLE_ATEMPO") if route=="BYPASS" else route
                    q=m.binding(x,cap,sup,value,[],CLAIM,actual)
                    y,r=m.render(x,cap,sup if req and route!="BYPASS" else None,value,authority_ref=CLAIM,authorize=lambda a:a==q,route=actual)
                s=score(x,y,ref,c,local)
                assert s["outside_exact"] and s["frames_exact"] and old.sha(x)==inp
                routes[route]=dict(receipt=r,score=s,rtf=(time.monotonic()-start)/2)
            row["units"][cap]=dict(input_sha256=inp,truth_sha256=old.sha(ref),routes=routes)
        rows.append(row)
    return rows
class Tests(unittest.TestCase):
    def test_panel(self):
        rows=panel()
        for row in rows[:2]:
            for u in row["units"].values():
                for q in u["routes"].values():self.assertEqual(q["receipt"]["output_sha256"],u["input_sha256"])
        for row in rows[2:4]:
            u=row["units"]["vocal.pitch.shift"]["routes"]
            q=u["RESAMPLE_ATEMPO"];self.assertEqual(q["receipt"]["state"],"RENDERED");self.assertLessEqual(q["score"]["shift_median_abs_cents"],15);self.assertLessEqual(q["score"]["shift_p95_abs_cents"],35);self.assertNotEqual(q["receipt"]["output_sha256"],row["units"]["vocal.pitch.shift"]["input_sha256"]);self.assertLessEqual(abs(q["receipt"]["raw_delta_frames"]),960)
        for row in rows[4:]:
            q=row["units"]["vocal.pitch.expression"]["routes"]["PHASE"]
            self.assertEqual(q["receipt"]["state"],"RENDERED",row["id"])
            self.assertNotEqual(q["receipt"]["output_sha256"],row["units"]["vocal.pitch.expression"]["input_sha256"])
            self.assertLessEqual(q["score"]["direct_contour_change"],.5)
            self.assertLessEqual(q["score"]["contour_delta"],.5)
            self.assertLessEqual(q["score"]["after_center_error_cents"],12)
        if os.environ.get("B01_DELTA_EVIDENCE"):
            with open(os.environ["B01_DELTA_EVIDENCE"],"w") as f:json.dump(dict(scope=m.SCOPE,rows=rows,rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,numpy=np.__version__),f,indent=2,sort_keys=True,allow_nan=False)
    def test_guards(self):
        x,_=fixture(5,True);cap="vocal.pitch.expression"
        for value,protected,state in [(205.,[[40000,41000]],"ABSTAIN_PROTECTED"),(None,[],"ABSTAIN_TARGET_REQUIRED")]:
            q=m.binding(x,cap,SUP,value,protected,CLAIM,"PHASE")
            y,r=m.render(x,cap,SUP,value,protected=protected,authority_ref=CLAIM,authorize=lambda a:a==q,route="PHASE")
            self.assertEqual(r["state"],state);self.assertTrue(np.array_equal(x,y))
        z=np.zeros_like(x);q=m.binding(z,cap,SUP,205.,[],CLAIM,"PHASE")
        self.assertEqual(m.render(z,cap,SUP,205.,authority_ref=CLAIM,authorize=lambda a:a==q,route="PHASE")[1]["state"],"ABSTAIN_UNVOICED")
        for fn in (None,lambda _:False,lambda _:1,lambda a:a=={**q,"pcm_sha256":"0"*64}):
            with self.assertRaises(ValueError):m.render(z,cap,SUP,205.,authority_ref=CLAIM,authorize=fn,route="PHASE")
        with self.assertRaises(ValueError):m.render(x,"vocal.pitch.shift",[0,len(x)],25,authority_ref=CLAIM,authorize=lambda _:True,route="RESAMPLE_ATEMPO")
    def test_pins(self):
        self.assertEqual(m.verify_runtime(),m.PINS)
        from unittest.mock import patch
        with patch.dict(m.PINS,{"/usr/bin/ffmpeg":"0"*64}):
            with self.assertRaises(ValueError):m.verify_runtime()

