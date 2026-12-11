import json,os,resource,time,unittest
from pathlib import Path
import numpy as np
from . import vocal_parameter_f11 as f
from . import vocal_production_l1 as m
CLAIM="F11:claim:7610647684"
ROWS=[("01","CLEAN_NO_REQUEST",[0]*6,False),("02","CLEAN_NEUTRAL",[0]*6,True),("03","POSITIVE_UP_DOWN",[0,1,3,0,-3,-1],True),("04","POSITIVE_DOWN_UP",[0,-1,-3,0,3,1],True),("05","ADVERSE_MISSING_ENERGY",[0,1,3,0,-3,-1],True),("06","ADVERSE_UNATTAINABLE",[0,0,15,0,-15,0],True)]
def fixture(i):
    _,_,offset,_=ROWS[i]
    t=np.arange(f.N)/48000
    phi=np.array([.1,.7,1.1,1.7,2.1,2.6])
    a=np.full(6,.06)
    if i==4:a[[2,4]]=0.
    tones=np.sin(2*np.pi*np.array(f.FREQS)[:,None]*t+phi[:,None])
    env=np.where(np.arange(f.N)<48000,.65,1.)
    x=(a@tones*env).astype("<f4")
    r=((a*10**(np.asarray(offset)/20))@tones*env)
    r=(r*np.sqrt(np.mean(x.astype(float)**2)/np.mean(r*r))).astype("<f4")
    if i in (0,1):r=x.copy()
    return x,r
def panel():
    rows=[]
    for i,(id,role,offset,explicit) in enumerate(ROWS):
        x,r=fixture(i);q=f.binding(x,r,CLAIM)
        start=time.monotonic()
        y,v=f.run(x,r if explicit else None,authority_ref=CLAIM,authorize=lambda p:p==q)
        assert m.sha(x)==q["source_sha256"] and m.sha(r)==q["reference_sha256"]
        assert m.sha(y)==v["output_sha256"] and len(y)==len(x)
        rows.append(dict(id=id,role=role,explicit=explicit,target_offsets_db=offset,receipt=v,final_score=f.score(x,y,r),wall_seconds=time.monotonic()-start))
    return rows
class Tests(unittest.TestCase):
    def test_panel(self):
        rows=panel()
        self.assertEqual([r["receipt"]["state"] for r in rows[:2]],["NO_CHANGE"]*2)
        self.assertEqual(rows[4]["receipt"]["state"],"ABSTAIN_MISSING_ENERGY")
        self.assertEqual(rows[5]["receipt"]["state"],"ABSTAIN_UNSATISFIED")
        for r in rows:
            v=r["receipt"]
            if v["state"]!="RENDERED":self.assertEqual(v["input_sha256"],v["output_sha256"])
            self.assertLessEqual(v.get("optimizer_calls",0),48)
            self.assertTrue(r["final_score"]["finite"])
        # Preserve positive failures as evidence of unmet objective, rather
        # than force a frontier disposition or relax the predeclared gates.
        for r in rows[2:4]:
            v=r["receipt"];self.assertEqual(v["attempt"]["passes"],v["state"]=="RENDERED")
            self.assertEqual(v["attempt"]["score"]["output_sha256"],v["attempt"]["render"]["output_sha256"])
            self.assertEqual(v["state"],"RENDERED")
            self.assertLessEqual(v["attempt"]["score"]["shape_rmse_db"],v["rule"]["score"]["shape_rmse_db"])
        self.assertFalse(rows[2]["receipt"]["unconstrained"]["passes"])
        self.assertTrue(rows[2]["receipt"]["rule"]["passes"])
        if os.environ.get("F11_EVIDENCE"):
            e=dict(scope=f.SCOPE,rows=rows,positive_passes=sum(r["receipt"]["state"]=="RENDERED" for r in rows[2:4]),rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,gates=f.GATES,limits=f.LIMITS)
            Path(os.environ["F11_EVIDENCE"]).write_text(json.dumps(e,sort_keys=True,indent=2,allow_nan=False)+"\n")
    def test_authority(self):
        x,r=fixture(2);q=f.binding(x,r,CLAIM)
        for auth in (None,lambda _:False,lambda _:1,lambda p:p=={**q,"reference_sha256":"0"*64},lambda p:p=={**q,"limits":{**q["limits"],"gpu_bytes":1}}):
            with self.assertRaises(ValueError):f.run(x,r,authority_ref=CLAIM,authorize=auth)
        with self.assertRaises(ValueError):f.run(x,r[:-1],authority_ref=CLAIM,authorize=lambda _:True)
        self.assertTrue(np.array_equal(f.run(x)[0],x))

