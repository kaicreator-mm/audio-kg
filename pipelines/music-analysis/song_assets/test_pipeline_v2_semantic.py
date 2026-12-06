import json
import copy
import sap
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
        reg=(D/"R03Q-CANDIDATE-MODULE-REGISTRY.json").read_bytes()
        receipt_bytes=[(D/n).read_bytes() for n in ("R03Q-PRESEAL-INTERFACE-RESULT.json","R03Q-COMPONENT-IMPORT-RESULT.json")]
        ev={r.sha(b):b for b in receipt_bytes}
        self.registry_args=dict(registry_raw=reg,registry_sha="e73a0f94f191e03f328167e370560cd0c8d605eddc6f9aefde731bf3884bd921",
            read_asset=lambda p:(ROOT/p).read_bytes(),read_evidence=ev.__getitem__,
            authorize=lambda b:r.load(b)["scope"]=="ADAPTATION_EVALUATION_ONLY" and r.load(b)["acceptedClaims"]==0)
        self.limits=dict(audio_bytes=65536,audio_frames=16000,response_bytes=65536,calls=1,timeout_seconds=60)
    def auth(self,source,usage,pin,audio,route):
        return (source,usage,pin,route)==(self.source["content_sha256"],"external_processing",r.sha(self.permission),sem.ROUTE)
    def prepare(self,**kw):
        opts=dict(authorize_local=lambda x:x==self.source,authorize_fixture=self.auth,registry_args=self.registry_args);opts.update(kw)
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
        return dict(expected_request_sha=qh,expected_response_sha=rh,authorize_fixture=self.auth,registry_args=self.registry_args,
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
    def test_current_registry_binding(self):
        b=self.prepare();raw=self.response(b);opts=self.args(b,raw)
        binding=r.load(b["binding"])
        self.assertEqual(len(binding["modules"]),2)
        self.assertEqual(r.load(b["brief"])["module_binding_sha256"],r.sha(b["binding"]))
        for change in (dict(read_asset=lambda p:(ROOT/p).read_bytes()+b"x"),
                       dict(read_evidence=lambda h:self.registry_args["read_evidence"](h)+b"x"),
                       dict(authorize=lambda _:False)):
            with self.subTest(change=list(change)),self.assertRaises(ValueError):
                sem.import_return(b,raw,**dict(opts,registry_args=dict(self.registry_args,**change)))

    def test_actual_indexed_candidates(self):
        b=self.prepare();raw=self.response(b);opts=self.args(b,raw)
        report,children,role_delta=sem.import_return(b,raw,**opts)
        root=pathlib.Path(self.tmp.name)/"sap";root.mkdir()
        artifacts,roles=sem.stage_candidates(root,b,raw,provenance_id="p06-fixture",**opts)
        self.assertEqual(roles,role_delta)
        with self.assertRaises(ValueError):sem.stage_candidates(root,b,raw,provenance_id="p06-fixture",**opts)
        source=self.source["content_sha256"]
        meta=c.canonical(dict(content_sha256=source,title=None,artist=None,language=None))
        (root/"metadata.json").write_bytes(meta)
        artifacts.append(dict(id="metadata",path="metadata.json",bytes=len(meta),sha256=r.sha(meta),
                              media_type="application/json",provenance_id="p06-fixture",waveform=None))
        comp={k:dict(status="NOT_RUN",reason="outside fixture scope",artifacts=[]) for k in c.COMPONENTS}
        comp["metadata"]=dict(status="PARTIAL",reason="fixture only",artifacts=["metadata"])
        comp["evidence"]=dict(status="PARTIAL",reason="candidate evidence only",artifacts=[a["id"] for a in artifacts if a["id"]!="metadata"])
        role_rows={k:dict(status="NOT_RUN",reason="not assessed",artifact_id=None,witness_sha256=None) for k in c.ROLES}
        role_rows.update(roles)
        role_rows["metadata"]=dict(status="PARTIAL",reason="fixture only",artifact_id="metadata",witness_sha256=None)
        profile=c.profile("generation-assets",source,{})
        snap=c.load_snapshot(b["snapshot"])
        desc=dict(format="audio-kg-song-asset/1",source=dict(content_sha256=source,bytes=self.source["bytes"],source_ref="fixture",decode_recipe_sha256=snap["recipe_sha256"]),
            timeline=snap["clock"],build=dict(id="0"*64,status="PARTIAL",producer_head="1"*40,
            producer_manifest_sha256=r.sha(report),plan_sha256=r.sha(b["request"]),profile_sha256=r.sha(c.canonical(profile))),
            rights={k:dict(status="UNKNOWN",receipt_sha256=None) for k in sap.USAGES},components=comp,
            provenance=[dict(id="p06-fixture",method="P06 synthetic candidate import; no provider")],
            artifacts=artifacts,acceptedClaims=0)
        summary=lambda text:dict(summary_md=text,summary_json={})
        sums=dict(package=dict(summary_md="P06 staged candidate evidence",summary_json={"sap_v2_output":c.output_descriptor(profile,role_rows)}),
            components={k:summary(k) for k in comp},artifacts={a["id"]:summary(a["path"]) for a in artifacts})
        sap.index(root,desc,sums,[],ROOT/"docs/architecture/v020/song-assets")
        indexed=c.read_indexed_output(root,None)
        self.assertEqual(indexed["status"],"PARTIAL")
        self.assertEqual(len(indexed["roles"]),24)
        self.assertTrue(all(v["status"]!="AVAILABLE" for v in indexed["roles"].values()))
        self.assertEqual(sem.read_indexed_candidates(root,b,raw,**opts),(report,roles))
        self.assertIn(b"SAP v2 output coverage",c.render_indexed_manifest(root,None))
        f=root/"evidence/p06-child-sections.json";f.write_bytes(f.read_bytes()+b"x")
        with self.assertRaises(ValueError):sem.read_indexed_candidates(root,b,raw,**opts)
        with self.assertRaises(ValueError):c.read_indexed_output(root,None)
        f.write_bytes(children["sections"])
        self.assertEqual(sem.read_indexed_candidates(root,b,raw,**opts),(report,roles))
if __name__=="__main__":unittest.main()
