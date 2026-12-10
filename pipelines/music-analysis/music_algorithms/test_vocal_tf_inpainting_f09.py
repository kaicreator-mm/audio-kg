import json, os, resource, time, unittest
import numpy as np
from .vocal_tf_inpainting_f09 import TightSTFT, detect, repair, _hash, _D, _Dt, _fit

N=4096; SUP=(1792,2304)
def fixtures():
    t=np.arange(N)/48000
    c=(.11*np.sin(2*np.pi*375*t+.2)+.07*np.sin(2*np.pi*750*t+.7)+.04*np.sin(2*np.pi*1500*t+.4)).astype(np.float32)
    A=TightSTFT(N)
    empty=np.zeros(A.shape(),bool)
    yield "default_clean",c,c.copy(),empty,False
    yield "explicit_clean",c,c.copy(),empty,True
    x=c.copy();x[1984:2112]=0;m=empty.copy();m[A.touches(1984,2112),:]=True
    yield "gap",c,x,m,True
    x=c.copy();i=np.arange(1920,2176);x[i]-=(.07*np.sin(2*np.pi*750*t[i]+.7)*np.hanning(len(i))).astype(np.float32)
    m=empty.copy();bins=np.isin(np.arange(256),[3,4,5,251,252,253]);m[np.ix_(A.touches(1920,2176),bins)]=True
    yield "tf_dropout",c,x,m,True
    clean=c.copy();i=np.arange(1792,1856);clean[i]+=(.35*np.sin(2*np.pi*3000*t[i])*np.hanning(len(i))).astype(np.float32)
    x=clean.copy();x[1984:2112]=0;m=empty.copy();m[A.touches(1984,2112),:]=True
    yield "compound_attack_gap",clean,x,m,True
    x=c.copy();x[SUP[0]:SUP[1]]=0;m=empty.copy();m[A.touches(*SUP),:]=True
    # Explicit adverse oversize mask is invalid outside support: evaluate all support mask, no fabricated truth.
    yield "severe",c,x,m,True

def panel():
    rows=[];A=TightSTFT(N)
    for name,clean,x,m,req in fixtures():
        est,confidence,reason=detect(x,SUP)
        labels={"tp":int((est&m).sum()),"fp":int((est&~m).sum()),"fn":int((~est&m).sum()),"tn":int((~est&~m).sum())}
        r={"id":name,"truth_sha256":_hash(clean),"input_sha256":_hash(x),"oracle_mask_sha256":_hash(m),"detection":labels,"event_presence":{"truth":bool(m.any()),"estimated":bool(est.any())},"confidence":confidence,"reason":reason,"routes":[]}
        bypass,br=repair(x,SUP,requested=False,authorized=True)
        assert np.array_equal(bypass,x)
        r["bypass_receipt"]=br
        r["estimated_mask_sha256"]=_hash(est)
        base=float(np.sum((x[SUP[0]:SUP[1]]-clean[SUP[0]:SUP[1]])**2))
        for route,mask in [("ALTERNATING",m),("ALTERNATING",None),("FIXED_AR",m),("SPECTRAL",m)]:
            before=time.monotonic();y,q=repair(x,SUP,requested=req,authorized=True,oracle_mask=mask,route=route)
            elapsed=time.monotonic()-before
            assert len(y)==len(x) and np.array_equal(y[:SUP[0]],x[:SUP[0]]) and np.array_equal(y[SUP[1]:],x[SUP[1]:])
            assert _hash(x)==r["input_sha256"]
            err=float(np.sum((y[SUP[0]:SUP[1]]-clean[SUP[0]:SUP[1]])**2))
            score={"before_error_energy":base,"after_error_energy":err,"improvement_db":float(10*np.log10(max(base,1e-20)/max(err,1e-20))) if base>0 else None}
            before_tf=float(np.sum(abs((A.analysis(x)-A.analysis(clean))[m])**2))
            after_tf=float(np.sum(abs((A.analysis(y)-A.analysis(clean))[m])**2))
            score.update(masked_tf_before=before_tf,masked_tf_after=after_tf,masked_tf_improvement_db=float(10*np.log10(max(before_tf,1e-20)/max(after_tf,1e-20))) if before_tf>0 else None,protected_sample_error_energy=float(np.sum((y[x==clean]-clean[x==clean])**2)))
            r["routes"].append({"mask":"ESTIMATED" if mask is None else "ORACLE","receipt":q,"score":score,"rtf":elapsed/(N/48000)})
        rows.append(r)
    return rows

class TestF09(unittest.TestCase):
    def test_tight_real_adjoint(self):
        rng=np.random.default_rng(41609)
        for n in (4096,4103):
            A=TightSTFT(n);x=rng.normal(size=n);z=rng.normal(size=A.shape())+1j*rng.normal(size=A.shape())
            self.assertLess(np.max(abs(A.adjoint(A.analysis(x))-x)),1e-12)
            self.assertAlmostEqual(float(np.vdot(A.analysis(x),z).real),float(np.dot(x,A.adjoint(z))),places=10)
    def test_ar_adjoint_and_local_normal(self):
        from scipy.linalg import cholesky_banded, cho_solve_banded
        rng=np.random.default_rng(41609);x=rng.normal(size=N);y=rng.normal(size=N);c=_fit(x,*SUP)
        self.assertAlmostEqual(float(np.dot(_D(x,c),y)),float(np.dot(x,_Dt(y,c))),places=9)
        a,b=SUP;v=rng.normal(size=b-a);q=np.zeros(N);q[a:b]=v
        bands=np.zeros((len(c),b-a));bands[0]=np.dot(c,c)+.3
        for k in range(1,len(c)):bands[k,:b-a-k]=np.dot(c[k:],c[:-k])
        rhs=_Dt(_D(q,c),c)[a:b]+.3*v
        self.assertLess(np.max(abs(cho_solve_banded((cholesky_banded(bands,lower=True),True),rhs)-v)),1e-10)
    def test_panel(self):
        rows=panel()
        for row in rows[:2]:
            self.assertTrue(all(q["receipt"]["output_sha256"]==row["input_sha256"] for q in row["routes"]))
        self.assertTrue(any(q["routes"][0]["receipt"]["status"]=="REPAIRED" and q["routes"][0]["score"]["improvement_db"]>0 for q in rows[2:4]))
        self.assertTrue(all(q["receipt"]["status"]=="ABSTAIN_MASK" for q in rows[5]["routes"]))
        self.assertNotEqual(rows[2]["routes"][0]["receipt"]["output_sha256"],rows[2]["routes"][2]["receipt"]["output_sha256"])
        for row in rows:
            for r in row["routes"]:
                if r["receipt"]["status"]=="REPAIRED":self.assertLessEqual(r["receipt"]["observed_residual"],.015)
        if os.environ.get("F09_EVIDENCE"):
            with open(os.environ["F09_EVIDENCE"],"w") as f:json.dump({"method":"F09-M01","rows":rows,"rss_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,"numpy":np.__version__},f,indent=2,sort_keys=True,allow_nan=False)
    def test_authority_geometry_masks(self):
        _,c,x,m,_=list(fixtures())[2]
        for auth in (False,1,None):
            y,r=repair(x,SUP,requested=True,authorized=auth,oracle_mask=m);self.assertTrue(np.array_equal(x,y));self.assertEqual(r["status"],"BLOCKED")
        with self.assertRaises(ValueError):repair(x.astype(float),SUP,requested=True,authorized=True)
        with self.assertRaises(ValueError):repair(x,SUP,requested=True,authorized=True,oracle_mask=np.ones_like(m))
        asym=m.copy();asym[np.flatnonzero(m.any(axis=1))[0],1]=False
        with self.assertRaises(ValueError):repair(x,SUP,requested=True,authorized=True,oracle_mask=asym)

