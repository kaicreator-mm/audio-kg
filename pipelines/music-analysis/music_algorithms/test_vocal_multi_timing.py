"""Exact predeclared synthetic B03 panel; no real audio, no listening claim."""
import copy, hashlib, json, os, resource, time, unittest
from pathlib import Path
import numpy as np
from . import vocal_multi_timing as m

N=192000
CLAIM="B03:claim:7597926648"
ROWS=[
 ("01","CLEAN_NO_REQUEST",[[24000,48000,48000,72000]],False),
 ("02","CLEAN_IDENTITY",[[24000,48000,48000,72000]],True),
 ("03","POSITIVE_FORWARD",[[24000,48000,49920,72000]],True),
 ("04","POSITIVE_BACKWARD",[[24000,48000,46080,72000]],True),
 ("05","ADVERSE_MULTI_TOUCH",[[24000,48000,49920,72000],[72000,96000,94080,120000]],True),
 ("06","ADVERSE_MARGIN",[[24000,35520,33600,72000],[72000,108480,110400,120000]],True)]
def signal(windows):
    t=np.arange(N,dtype=float)
    x=.05*np.cos(2*np.pi*200*t/48000)
    for a,s,d,b in windows:
        u=t-s
        x+=.45*np.exp(-.5*(u/120)**2)*np.cos(2*np.pi*3500*u/48000)
    return x.astype("<f4")

def observe(y,windows):
    # Independent fixed detector; sees actual waveform, not expected target.
    e=np.convolve(np.diff(y.astype(float),prepend=float(y[0]))**2,np.ones(241)/241,mode="same")
    return [int(a+np.argmax(e[a:b])) for a,s,d,b in windows]

def pitch(y,windows,which):
    cents=[]
    for a,s,d,b in windows:
        center=s if which=="source" else d
        for l,r in ((a,center),(center,b)):
            mid=(l+r)//2
            z=y[mid-2048:mid+2048].astype(float)
            power=np.abs(np.fft.rfft(z*np.hanning(len(z)),32768))
            k=int(np.argmax(power[1:])+1)
            p,q,r=np.log(np.maximum(power[k-1:k+2],1e-30))
            hz=(k+.5*(p-r)/(p-2*q+r))*48000/32768
            cents.append(float(abs(1200*np.log2(hz/200))))
    return float(np.median(cents)),cents

def score(x,y,w,which):
    obs=observe(y,w);ref=[v[2] for v in w]
    err=[abs(a-b)/48 for a,b in zip(obs,ref)]
    f0,all_f0=pitch(y,w,which)
    core=[bool(np.array_equal(x[s-240:s+241],y[d-240:d+241])) for a,s,d,b in w]
    last=0;outside=True
    for a,s,d,b in w:
        outside &= bool(np.array_equal(x[last:a],y[last:a]) and x[a]==y[a] and x[b-1]==y[b-1])
        last=b
    outside &= bool(np.array_equal(x[last:],y[last:]))
    maxjump=float(np.max(abs(np.diff(y.astype(float)))))
    oldjump=float(np.max(abs(np.diff(x.astype(float)))))
    return dict(observed_frames=obs,expected_frames=ref,event_errors_ms=err,median_ms=float(np.median(err)),
                p95_ms=float(np.percentile(err,95)),mapped_f0_median_cents=f0,mapped_f0_all_cents=all_f0,
                core_exact=core,outside_and_edges_exact=outside,frames_exact=len(y)==len(x),
                max_adjacent_jump=maxjump,input_max_adjacent_jump=oldjump,jump_guard=maxjump<=oldjump+.1,
                output_peak=float(np.max(abs(y))),natural_timing="NOT_ASSESSED",audible_junction="NOT_ASSESSED")

def timed(x,w,explicit,protect):
    req=m.binding(x,w,protect,CLAIM)
    # Test harness owns fixture admission; scope/recipe/input hash/role exact.
    t=time.monotonic();c=time.process_time()
    y,r=m.render(x,w if explicit else None,protect=protect,authority_ref=CLAIM,authorize=lambda q:q==req)
    wall=time.monotonic()-t;cpu=time.process_time()-c
    rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
    assert wall<=120 and rss<=1073741824
    assert r["output_sha256"]==m.sha(y) and r["input_sha256"]==m.sha(x)
    assert r["clock_map"]==(m.validate_windows(len(x),w) if r["run_status"]=="RENDERED" else {"source":[0,len(x)],"target":[0,len(x)],"nominal_only":True})
    return y,dict(render=r,wall_seconds=wall,cpu_seconds=cpu,peak_rss_bytes=rss,input_duration_seconds=N/48000,
                 real_time_factor=wall/(N/48000),latency={"algorithmic":"offline_nonstreaming","wall_seconds":wall},
                 cleanup="IN_MEMORY_NO_ARTIFACT_WRITES",scope=m.SCOPE)

def passes(s):
    return (s["median_ms"]<=20 and s["p95_ms"]<=50 and s["mapped_f0_median_cents"]<=25 and
            s["outside_and_edges_exact"] and s["frames_exact"] and s["jump_guard"] and s["output_peak"]<=1)

def panel():
    baselines=[]
    for fid,role,w,explicit in ROWS:
        x=signal(w);base,br=timed(x,w,explicit,False)
        bs=score(x,base,w,"target")
        bypass=score(x,x,w,"source")
        baselines.append((fid,role,w,explicit,x,base,br,bs,bypass))
    # The only predeclared repair is triggered by actual baseline core loss.
    loss=sum(not q for fid,role,w,e,x,y,br,bs,bp in baselines if fid not in ("01","02") for q in bs["core_exact"])
    assert loss>0,"no measured optimization gap: use measured NO_CHANGE disposition rather than force repair"
    results=[]
    for fid,role,w,explicit,x,base,br,bs,bypass in baselines:
        before=m.sha(x)
        y,cr=timed(x,w,explicit,True)
        s=score(x,y,w,"target")
        assert before==m.sha(x)
        assert passes(s),(fid,s)
        assert all(s["core_exact"]),(fid,s)
        if fid in ("01","02"):
            assert np.array_equal(x,y) and cr["render"]["run_status"]=="NOT_RUN"
        else:
            assert before!=m.sha(y) and cr["render"]["run_status"]=="RENDERED"
        results.append(dict(id=fid,role=role,windows=w,input_pcm_sha256=before,bypass=bypass,
                    baseline=dict(receipt=br,score=bs,engineering_pass=passes(bs)),
                    candidate=dict(receipt=cr,score=s,engineering_pass=passes(s)),
                    protected_core_changed_vs_baseline=not np.array_equal(base,y)))
    all_errors=[e for row in results for e in row["candidate"]["score"]["event_errors_ms"]]
    return dict(format="audio-kg-r42-b03-l1/1",scope=m.SCOPE,task_pack="#424@7597912904",claim="#424@7597926648",
        required_units=["vocal.timing.edit","vocal.timing.transient"],fixture_count_per_unit=6,clean_count=2,adverse_count=2,
        source_free=True,fixture_recipe="48k mono 4s, 200Hz .05 cos, 3500Hz .45 Gaussian marker sigma120 frames; six frozen rows",
        baseline_pin="83b13dec3ce582b596270300cc42503ba91d521d",baseline_core_losses=loss,
        repair="single translated protected core + cosine shoulder, same input/clock/comparator",
        atempo={"status":"NOT_RUN_PIN_MISMATCH","expected":"bdf6aabffdba7411edff8d36c389d695257fcdf823d196020176e117612862f6",
                "observed":"341447cfff51ff528cf530eb111542306cffc1f1f6a51726e6327b655d6860be"},
        rows=results,aggregate_event_count=len(all_errors),aggregate_median_ms=float(np.median(all_errors)),
        aggregate_p95_ms=float(np.percentile(all_errors,95)),numpy=np.__version__,
        independent_synthetic_truth="analytic known marker center and 200Hz, independent fixed detector, no natural claim",
        professional_quality="NOT_ASSESSED",listening="NOT_ASSESSED",L2="NOT_CLAIMED",L3="NOT_CLAIMED",
        frontier_F08="DEFERRED",historical_X47="FAIL_RETAINED",production_adoption=False,execution_authority=False,
        resource_cleanup="temporary sandbox and offline venv removed by enclosing job")

class Tests(unittest.TestCase):
    def test_actual_panel(self):
        report=panel()
        self.assertEqual(len(report["rows"]),6)
        self.assertEqual(len(report["required_units"]),2)
        if os.environ.get("B03_EVIDENCE"):
            Path(os.environ["B03_EVIDENCE"]).write_text(json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+"\n")
        print("B03_PANEL",json.dumps({"baseline_core_losses":report["baseline_core_losses"],"median_ms":report["aggregate_median_ms"],"p95_ms":report["aggregate_p95_ms"],"rows":[[r["id"],r["baseline"]["score"]["median_ms"],r["candidate"]["score"]["median_ms"],r["candidate"]["score"]["mapped_f0_median_cents"],r["candidate"]["receipt"]["real_time_factor"]] for r in report["rows"]]}),flush=True)
    def test_invalid(self):
        w=ROWS[2][2];x=signal(w)
        invalid=[[],[[24000,48000,48001,72000]],[[24000,48000.,49920,72000]],
                 [[24000,48000,49920,72000],[71000,96000,94080,120000]],
                 [[24000,33520,31600,72000]],[[24000,48000,49920,72000]]*5,
                 [[24000,True,49920,72000]],[[24000,48000,49920,N+1]]]
        for q in invalid:
            with self.assertRaises(ValueError):m.render(x,q,protect=True,authority_ref=CLAIM,authorize=lambda _:True)
        for bad in [x.astype(float),x.reshape(2,-1),np.full(N,np.nan,dtype="<f4"),np.full(N,1.1,dtype="<f4"),x[:100]]:
            with self.assertRaises(ValueError):m.render(bad)
    def test_authority_and_immutability(self):
        w=ROWS[2][2];x=signal(w);orig=m.sha(x)
        req=m.binding(x,w,True,CLAIM)
        for f in (None,lambda q:False,lambda q:1,lambda q:(_ for _ in ()).throw(RuntimeError("deny")),
                  lambda q:q=={**req,"source_pcm_sha256":"0"*64},
                  lambda q:q=={**req,"resources":{**req["resources"],"gpu_bytes":1}}):
            with self.assertRaises(ValueError):m.render(x,w,protect=True,authority_ref=CLAIM,authorize=f)
        self.assertEqual(m.sha(x),orig)
        y,r=m.render(x);self.assertIsNot(y,x);self.assertTrue(np.array_equal(x,y));self.assertEqual(r["route"],"NO_CHANGE")
    def test_actual_map(self):
        q=m.validate_windows(N,ROWS[4][2])
        self.assertEqual(q["source"],[0,24000,48000,72000,96000,120000,N])
        self.assertEqual(q["target"],[0,24000,49920,72000,94080,120000,N])
        self.assertTrue(q["nominal_only"])
if __name__=="__main__":unittest.main(verbosity=2)
