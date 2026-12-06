import copy
import pathlib
import tempfile
import unittest
import numpy as np
import soundfile as sf
import pipeline_v2_intent as p
import pipeline_v2_prepare as prep
import pipeline_v2_semantic as sem
import r03q_combined as r
import sap_v2_contract as c

ROOT=pathlib.Path(__file__).resolve().parents[3]
D=ROOT/"docs/architecture/v020/sap-v2"

class Semantic(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=pathlib.Path(self.tmp.name)/"source.wav"
        sf.write(self.path,.1*np.sin(2*np.pi*440*np.arange(16000)/16000),16000,subtype="PCM_16")
        self.source=p.source_identity(self.path,r.sha(self.path.read_bytes()),"fixture",{})
        budget=dict(cpu_seconds=30,gpu_seconds=0,storage_bytes=1000000,provider_calls=0,provider_timeout_seconds=0)
        plan=p.draft(self.source,"analysis",budget,separation=False,semantic=False)
        self.intent=p.freeze(plan,{k:"1"*64 for k in plan["stages"]},{k:"2"*64 for k in plan["stages"]},
                         {"analysis":"3"*64},lambda *a:True,lambda *a:True)
        self.prepared,self.samples=prep.prepare(self.path,self.source,authorize=lambda x:x==self.source)
        self.prompt=(D/"R03Q-COMBINED-AUDIO-PROMPT.md").read_bytes()
        self.schema=(D/"R03Q-COMBINED-RESPONSE.schema.json").read_bytes()
        self.permission=b"fixture permission, no dispatch"
        self.limits=dict(audio_bytes=65536,audio_frames=16000,response_bytes=65536,calls=1,timeout_seconds=60)
    def auth(self,source,usage,pin,audio,route):
        return (source,usage,pin,route)==(self.source["content_sha256"],"external_processing",r.sha(self.permission),sem.ROUTE)
    def prepare(self,**kw):
        opts=dict(authorize_local=lambda x:x==self.source,authorize_fixture=self.auth);opts.update(kw)
        return sem.prepare_request(self.path,self.intent,r.sha(self.intent),self.prepared,self.samples,
                 r.sha(self.prepared),1000,15000,self.prompt,self.schema,self.permission,self.limits,**opts)
    def response(self,b):
        obs=lambda k:dict(status="CANDIDATE",reason=None,items=[dict(text="synthetic candidate",evidence=[dict(kind="SUPPLIED",evidence_id=k)])])
        return c.canonical(dict(format="audio-kg-r03q-combined-response/1",request_sha256=r.sha(b["request"]),
            source_sha256=self.source["content_sha256"],audio_access="NOT_ACCESSIBLE",acceptedClaims=0,
            components={"lyrics":obs("later-evidence"),"sections":obs("source-clock")},
            dimensions={"overall":obs("decoded-quality"),"harmony":{"bad":"child"}}))
    def args(self,b,raw):
        qh=r.sha(b["request"]);rh=r.sha(raw)
        return dict(expected_request_sha=qh,expected_response_sha=rh,authorize_fixture=self.auth,
               authorize_import=lambda s,q,h:(s,q,h)==(self.source["content_sha256"],qh,rh))
    def test_actual_encoded_preseal(self):
        b=self.prepare();s=c.load_snapshot(b["snapshot"])
        self.assertEqual(s["audio"]["start_frame"],1000)
        self.assertEqual(s["audio"]["end_frame"],15000)
        self.assertEqual(s["audio"]["sha256"],r.sha(b["audio"]))
        self.assertEqual(b,self.prepare())
        self.assertEqual(r.load(b["brief"])["snapshot_sha256"],r.sha(b["snapshot"]))
    def test_mixed_candidate_import_and_readback(self):
        b=self.prepare();raw=self.response(b);opts=self.args(b,raw)
        report,children,roles=sem.import_return(b,raw,**opts)
        self.assertEqual(set(children),{"sections","review:overall"})
        self.assertEqual(roles["lyrics"]["status"],"FAILED")
        self.assertEqual(roles["expression"]["status"],"NOT_RUN")
        self.assertEqual(roles["review"]["status"],"PARTIAL")
        self.assertEqual(sem.readback(b,raw,report,children,roles,**opts)["quality"],"NOT_ASSESSED")
        self.assertTrue(all(v["status"]!="AVAILABLE" for v in roles.values()))
        with self.assertRaises(ValueError):sem.readback(b,raw,report+b"x",children,roles,**opts)
    def test_current_authority_and_byte_drift(self):
        b=self.prepare();raw=self.response(b);opts=self.args(b,raw)
        for key in ("audio","mapping","brief","prompt","schema","permission"):
            with self.subTest(key=key),self.assertRaises(ValueError):
                sem.import_return(dict(b,**{key:b[key]+b"x"}),raw,**opts)
        with self.assertRaises(ValueError):self.prepare(authorize_local=lambda *a:False)
        with self.assertRaises(ValueError):self.prepare(authorize_fixture=lambda *a:False)
        with self.assertRaises(ValueError):sem.import_return(b,raw,**dict(opts,authorize_fixture=lambda *a:False))
        with self.assertRaises(ValueError):sem.import_return(b,raw,**dict(opts,authorize_import=lambda *a:False))
        with self.assertRaises(ValueError):sem.import_return(b,raw+b" ",**opts)
if __name__=="__main__":unittest.main()
