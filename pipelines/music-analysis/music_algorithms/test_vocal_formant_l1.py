import json,os,time,resource,unittest
import numpy as np
from scipy.signal import lfilter,correlate,freqz
from scipy.optimize import least_squares
from . import vocal_formant_l1 as m
from . import vocal_pitch_l1_delta as b01
from . import vocal_pitch_l1 as old
CLAIM="B02:claim:7603927004";SUP=[24000,72000];N=96000
ROWS=[("clean_default",0,False),("clean_explicit",0,True),("positive_up",10,True),("positive_down",-10,True),("b01_shift",10,True),("unvoiced",10,True)]
def poles(f1):
    p=[]
    for f,bw in ((f1,110),(1550,150)):
        r=np.exp(-np.pi*bw/48000);w=2*np.pi*f/48000
        p.extend([r*np.cos(w)+1j*r*np.sin(w),r*np.cos(w)-1j*r*np.sin(w)])
    return np.poly(p).real
def signal(f1,period=400,phase=0,peak=.25):
    e=np.zeros(N);e[phase::period]=1.
    x=lfilter([1.],poles(f1),e);return (x*(peak/np.max(abs(x)))).astype("<f4")
def fixture(i):
    name,value,req=ROWS[i];x=signal(750);ref=signal(750*(1+value/100),phase=17,peak=.23);b=None
    if i==4:
        q=b01.binding(x,"vocal.pitch.shift",[0,N],50,[],CLAIM,"RESAMPLE_ATEMPO")
        x,b=b01.render(x,"vocal.pitch.shift",[0,N],50,authority_ref=CLAIM,authorize=lambda a:a==q,route="RESAMPLE_ATEMPO")
        assert b["state"]=="RENDERED"
        ref=signal(750,period=round(48000/(120*2**(50/1200))),phase=17,peak=.23)
    if i==5:
        rng=np.random.default_rng(42301);x[SUP[0]:SUP[1]]=(.04*rng.normal(size=48000)).astype("<f4")
        x[18000:18512]=(.04*rng.normal(size=512)*np.hanning(512)).astype("<f4")
    return x,ref,b
def measure(x):
    a,b=SUP;z=x[a+4800:b-4800].astype(float)
    c=correlate(z,z,method="fft")[len(z)-1:];k=240+int(np.argmax(c[240:601]))
    if c[0]<=1e-12 or c[k]/c[0]<.6:return None
    p,q,r=c[k-1:k+2];lag=k+.5*(p-r)/(p-2*q+r);f0=48000/lag
    nfft=262144;spec=abs(np.fft.rfft(z*np.hanning(len(z)),nfft));freq=[];amps=[]
    for n in range(1,int(3500/f0)+1):
        center=n*f0;lo=int((center-20)*nfft/48000);hi=int((center+20)*nfft/48000)+1
        k0=lo+int(np.argmax(spec[lo:hi]));v=np.log(np.maximum(spec[k0-1:k0+2],1e-30));d=.5*(v[0]-v[2])/(v[0]-2*v[1]+v[2])
        freq.append((k0+d)*48000/nfft);amps.append(float(v[1]-.25*(v[0]-v[2])*d))
    w=np.exp(-2j*np.pi*np.asarray(freq)/48000)
    def pred(p):
        a=np.ones_like(w)
        for f,bw in ((p[0],p[2]),(p[1],p[3])):
            r=np.exp(-np.pi*bw/48000);a*=1-2*r*np.cos(2*np.pi*f/48000)*w+r*r*w*w
        v=-np.log(np.maximum(abs(a),1e-30));return v-v.mean()
    obs=np.asarray(amps);obs-=obs.mean()
    fit=least_squares(lambda p:pred(p)-obs,[700,1500,120,160],bounds=([450,1200,40,40],[1100,2200,300,300]),max_nfev=100)
    return dict(f0_hz=float(f0),formants_hz=fit.x[:2].tolist(),bandwidths_hz=fit.x[2:].tolist(),harmonic_log_amplitudes=obs.tolist(),model_residual=float(np.sqrt(np.mean(fit.fun**2))))
def score(x,y,cap,i,value):
    before,after=measure(x),measure(y);a,b=SUP
    r=dict(before=before,after=after,frames_exact=len(x)==len(y),outside_exact=bool(np.array_equal(x[:a],y[:a]) and np.array_equal(x[b:],y[b:])),edge_exact=bool(x[a]==y[a] and x[b-1]==y[b-1]))
    if before is None or after is None:return r
    target=750*(1+value/100) if i!=4 else (750 if cap.endswith("restore") else 750*2**(50/1200)*1.1)
    e0=abs(before["formants_hz"][0]-target);e1=abs(after["formants_hz"][0]-target)
    r.update(target_f1_hz=target,before_error_hz=e0,after_error_hz=e1,restoration_reduction_percent=100*(e0-e1)/max(e0,1e-12),f0_shift_abs_cents=abs(1200*np.log2(after["f0_hz"]/before["f0_hz"])),f2_change_hz=after["formants_hz"][1]-before["formants_hz"][1],relative_displacement_error_percent=100*abs((after["formants_hz"][0]-before["formants_hz"][0])-750*value/100)/max(abs(750*value/100),1e-12) if value else None,harmonic_change_db=float(np.sqrt(np.mean((np.asarray(after["harmonic_log_amplitudes"])-before["harmonic_log_amplitudes"])**2))*20/np.log(10)) if len(after["harmonic_log_amplitudes"])==len(before["harmonic_log_amplitudes"]) else None)
    return r
def panel():
    rows=[]
    for i,(name,value,req) in enumerate(ROWS):
        x,ref,b01r=fixture(i);inp=old.sha(x);row=dict(id=name,input_sha256=inp,reference_sha256=old.sha(ref),b01=b01r,units={})
        for cap in m.CAPS:
            ctrl=cap.endswith("control");val=value if ctrl else None;rf=None if ctrl else ref;routes={}
            for route in (("BYPASS","LPC") if ctrl else ("BYPASS","X41","LPC")):
                actual="LPC" if route=="BYPASS" else route
                q=m.binding(x,cap,SUP,val,rf,[],CLAIM,actual)
                t=time.monotonic();y,r=m.render(x,cap,SUP if req and route!="BYPASS" else None,val,reference=rf,authority_ref=CLAIM,authorize=lambda a:a==q,route=actual)
                s=score(x,y,cap,i,value)
                assert s["outside_exact"] and s["frames_exact"] and s["edge_exact"] and old.sha(x)==inp
                routes[route]=dict(receipt=r,score=s,rtf=(time.monotonic()-t)/2)
            row["units"][cap]=routes
        rows.append(row)
    return rows
class Tests(unittest.TestCase):
    def test_panel(self):
        rows=panel()
        for row in rows[:2]:
            for routes in row["units"].values():self.assertEqual(routes["LPC"]["receipt"]["output_sha256"],row["input_sha256"])
        for row in rows[2:4]:
            for cap,routes in row["units"].items():
                r=routes["LPC"];s=r["score"]
                self.assertEqual(r["receipt"]["state"],"RENDERED",(row["id"],cap,r))
                self.assertNotEqual(r["receipt"]["output_sha256"],row["input_sha256"])
                self.assertLessEqual(s["f0_shift_abs_cents"],15)
                self.assertGreater(s["harmonic_change_db"],0)
                if cap.endswith("control"):self.assertLessEqual(s["relative_displacement_error_percent"],10)
                else:
                    self.assertGreaterEqual(s["restoration_reduction_percent"],10)
                    self.assertLessEqual(s["after_error_hz"],routes["X41"]["score"]["after_error_hz"]+1e-6)
        self.assertEqual(rows[4]["b01"]["state"],"RENDERED")
        self.assertEqual(rows[4]["b01"]["output_sha256"],rows[4]["input_sha256"])
        for cap,routes in rows[4]["units"].items():
            self.assertEqual(routes["LPC"]["receipt"]["state"],"RENDERED")
            self.assertLessEqual(routes["LPC"]["score"]["f0_shift_abs_cents"],15)
        self.assertGreaterEqual(rows[4]["units"]["vocal.timbre.restore"]["LPC"]["score"]["restoration_reduction_percent"],10)
        self.assertLessEqual(rows[4]["units"]["vocal.timbre.restore"]["LPC"]["score"]["after_error_hz"],rows[4]["units"]["vocal.timbre.restore"]["X41"]["score"]["after_error_hz"])
        for routes in rows[5]["units"].values():
            self.assertEqual(routes["LPC"]["receipt"]["state"],"ABSTAIN_SOURCE_MODEL")
            self.assertEqual(routes["LPC"]["receipt"]["output_sha256"],rows[5]["input_sha256"])
        if os.environ.get("B02_EVIDENCE"):
            with open(os.environ["B02_EVIDENCE"],"w") as f:json.dump(dict(scope=m.SCOPE,rows=rows,rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,numpy=np.__version__),f,indent=2,sort_keys=True,allow_nan=False)
    def test_guards(self):
        x,ref,_=fixture(2);cap="vocal.timbre.restore"
        q=m.binding(x,cap,SUP,None,ref,[[40000,41000]],CLAIM,"LPC")
        y,r=m.render(x,cap,SUP,reference=ref,protected=[[40000,41000]],authority_ref=CLAIM,authorize=lambda a:a==q)
        self.assertEqual(r["state"],"ABSTAIN_PROTECTED");self.assertTrue(np.array_equal(x,y))
        q=m.binding(x,cap,SUP,None,ref,[],CLAIM,"LPC")
        for f in (None,lambda _:False,lambda _:1,lambda a:a=={**q,"reference_sha256":"0"*64},lambda a:a=={**q,"resources":{**q["resources"],"gpu_bytes":1}}):
            with self.assertRaises(ValueError):m.render(x,cap,SUP,reference=ref,authority_ref=CLAIM,authorize=f)
        with self.assertRaises(ValueError):m.render(x,cap,SUP,reference=ref[:-1],authority_ref=CLAIM,authorize=lambda _:True)
        with self.assertRaises(ValueError):m.render(x,"vocal.formant.control",SUP,25,authority_ref=CLAIM,authorize=lambda _:True)
        z=np.zeros_like(ref);q=m.binding(x,cap,SUP,None,z,[],CLAIM,"LPC")
        self.assertEqual(m.render(x,cap,SUP,reference=z,authority_ref=CLAIM,authorize=lambda a:a==q)[1]["state"],"ABSTAIN_REFERENCE_MODEL")

