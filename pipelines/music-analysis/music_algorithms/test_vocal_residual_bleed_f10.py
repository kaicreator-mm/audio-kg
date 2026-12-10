import json,os,time,resource,unittest
import numpy as np
from .vocal_residual_bleed_f10 import frozen_separator,repair,features,analysis,digest,FROZEN_SEPARATOR
from .separation import si_sdr

N=16384;SUP=(4096,12288)
def panel_inputs():
    t=np.arange(N)/48000
    d=(.12*np.sin(2*np.pi*375*t+.2)+.08*np.sin(2*np.pi*750*t+.6)+.04*np.sin(2*np.pi*1125*t+.3)).astype(np.float32)
    zero=np.zeros(N,np.float32)
    yield "clean_default",d,zero,False
    yield "clean_explicit",d,zero,True
    o=(.10*np.sin(2*np.pi*1500*t+.4)+.08*np.sin(2*np.pi*2250*t+.8)).astype(np.float32)
    yield "positive_stable",d,o,True
    o=((.10*np.sin(2*np.pi*1687.5*t+.4)+.08*np.sin(2*np.pi*2625*t+.8))*(.65+.35*np.sin(2*np.pi*7*t))).astype(np.float32)
    yield "positive_varying",d,o,True
    target=d.copy();i=np.arange(N//2-128,N//2+128)
    target[i]+=(.15*np.hanning(len(i))*np.sin(2*np.pi*3000*t[i])).astype(np.float32)
    o=(.10*np.sin(2*np.pi*750*t+.7)+.08*np.sin(2*np.pi*2250*t+.8)).astype(np.float32)
    yield "overlap_attack",target,o,True
    o=(1e-5*np.sin(2*np.pi*2250*t)).astype(np.float32)
    yield "weak_other",d,o,True

def score(dry,other,est,y):
    a,b=SUP
    d=dry[a:b].astype(float);o=other[a:b].astype(float)
    def e(x):return float(np.dot(x,x))
    def proj(x):
        x=x[a:b].astype(float)
        # Joint least squares separates projection even for correlated known sources.
        A=np.column_stack((d,o)) if e(o)>1e-20 else d[:,None]
        c=np.linalg.lstsq(A,x,rcond=None)[0]
        return float(c[0]),float(c[1]) if len(c)==2 else None,e(x-A@c),e(x-d)
    p,q=proj(est),proj(y)
    def db(v,w):return float(10*np.log10(max(v,1e-30)/max(w,1e-30)))
    s0=si_sdr(d[:,None],est[a:b,None]);s1=si_sdr(d[:,None],y[a:b,None])
    return {"baseline_si_sdr":s0,"after_si_sdr":s1,"si_sdr_gain_db":s1["db"]-s0["db"] if s0["db"] is not None and s1["db"] is not None else None,"error_gain_db":db(p[3],q[3]),"target_gain_before":p[0],"target_gain_after":q[0],"target_projection_loss_db":db(p[0]**2,q[0]**2),"other_gain_before":p[1],"other_gain_after":q[1],"bleed_attenuation_db":db(p[1]**2,q[1]**2) if p[1] is not None else None,"unexplained_error_energy_before":p[2],"unexplained_error_energy_after":q[2]}

def panel():
    rows=[]
    for name,d,o,req in panel_inputs():
        m=(d+o).astype(np.float32);T,O=frozen_separator(m)
        h=[digest(x) for x in (m,T,O)]
        row={"id":name,"dry_truth_sha256":digest(d),"other_truth_sha256":digest(o),"input_hashes":h,"separator":FROZEN_SEPARATOR,"routes":[]}
        for route in ("BYPASS","GENERIC","SPECIALIZED","NEUTRALIZED"):
            start=time.monotonic()
            y,r=repair(m,T,O,SUP,requested=req and route!="BYPASS",authorized=True,route="GENERIC" if route=="BYPASS" else route)
            elapsed=time.monotonic()-start
            assert [digest(x) for x in (m,T,O)]==h
            assert len(y)==len(T) and np.array_equal(y[:SUP[0]],T[:SUP[0]]) and np.array_equal(y[SUP[1]:],T[SUP[1]:])
            row["routes"].append({"name":route,"receipt":r,"score":score(d,o,T,y),"rtf":elapsed/(N/48000)})
        rows.append(row)
    return rows

class F10Tests(unittest.TestCase):
    def test_frozen_separator(self):
        _,d,o,_=list(panel_inputs())[2];m=d+o;T,O=frozen_separator(m);T2,O2=frozen_separator(m)
        self.assertTrue(np.array_equal(T,T2) and np.array_equal(O,O2))
        self.assertFalse(np.array_equal(T,d))
        self.assertGreater(np.max(abs(m-T-O)),0)
    def test_panel(self):
        rows=panel()
        for row in rows:
            G,S,Z=[row["routes"][i]["receipt"] for i in (1,2,3)]
            self.assertEqual(G["output_sha256"],Z["output_sha256"])
            self.assertEqual(G.get("bands"),Z.get("bands"))
            self.assertEqual(G.get("eligible_sha256"),S.get("eligible_sha256"))
            self.assertEqual(G.get("protection_sha256"),S.get("protection_sha256"))
            self.assertEqual(G.get("descriptors_sha256"),S.get("descriptors_sha256"))
        for row in (rows[0],rows[1],rows[5]):
            self.assertTrue(all(q["receipt"]["output_sha256"]==row["input_hashes"][1] for q in row["routes"]))
        self.assertTrue(any(r["routes"][2]["receipt"]["output_sha256"]!=r["routes"][1]["receipt"]["output_sha256"] and r["routes"][2]["score"]["error_gain_db"]>0 for r in rows[2:4]))
        for row in rows:
            for r in row["routes"]:
                q=r["receipt"]
                if "bands" in q:
                    self.assertEqual(q["protected_nonzero_delta"],0)
                    self.assertEqual(q["outside_frame_nonzero_delta"],0)
                    self.assertLessEqual(q["max_relative_subtraction"],.80000001)
                for b in r["receipt"].get("bands",[]):
                    self.assertLessEqual(abs(complex(*b["coefficient"])),.60000001)
                    raw=complex(*b["weighted_cross"])/(b["weighted_power"]+b["ridge_penalty"]+1e-12)
                    self.assertAlmostEqual(abs(raw-complex(*b["raw"])),0.,places=12)
        if os.environ.get("F10_EVIDENCE"):
            with open(os.environ["F10_EVIDENCE"],"w") as f:json.dump({"method":"F10-M01","rows":rows,"rss_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,"numpy":np.__version__},f,indent=2,sort_keys=True,allow_nan=False)
    def test_authority_and_geometry(self):
        _,d,o,_=list(panel_inputs())[2];m=d+o;T,O=frozen_separator(m)
        for auth in (False,1,None):
            y,r=repair(m,T,O,SUP,requested=True,authorized=auth);self.assertTrue(np.array_equal(y,T));self.assertEqual(r["status"],"BLOCKED")
        self.assertEqual(repair(m,T,O,SUP,requested=True,authorized=True,separator_version="OTHER")[1]["status"],"BLOCKED")
        with self.assertRaises(ValueError):repair(m,T,O[:-1],SUP,requested=True,authorized=True)
        with self.assertRaises(ValueError):repair(m,T,O,(0,100),requested=True,authorized=True)

