"""Actual local P02 WAV/manual candidate request and bounded return."""
import pathlib,tempfile,unittest
import sap
import numpy as np
import soundfile as sf
import pipeline_v2_intent as p
import pipeline_v2_prepare as prep
import pipeline_v2_semantic_manual as m
import pipeline_v2_semantic as sem
import r03q_combined as r
import sap_v2_contract as c

ROOT=pathlib.Path(__file__).resolve().parents[3]
D=ROOT/"docs/architecture/v020/sap-v2"

class Manual(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=pathlib.Path(self.tmp.name)/"source.wav"
        sf.write(self.path,.1*np.sin(2*np.pi*440*np.arange(16000)/16000),16000,subtype="PCM_16")
        self.source=p.source_identity(self.path,r.sha(self.path.read_bytes()),"synthetic",{})
        self.permission=b"synthetic exact manual scope; no transfer"
        budget=dict(cpu_seconds=30,gpu_seconds=0,storage_bytes=1000000,provider_calls=1,provider_timeout_seconds=60)
        plan=p.draft(self.source,"analysis",budget,separation=False,semantic=True)
        self.intent=p.freeze(plan,{k:"1"*64 for k in plan["stages"]},{k:"2"*64 for k in plan["stages"]},
            {"analysis":"3"*64,"external_processing":r.sha(self.permission)},lambda *a:True,lambda *a:True)
        self.prepared,self.samples=prep.prepare(self.path,self.source,authorize=lambda s:s==self.source)
        reg=(D/"R03Q-CANDIDATE-MODULE-REGISTRY.json").read_bytes()
        ev={r.sha(b):b for b in [(D/n).read_bytes() for n in ("R03Q-PRESEAL-INTERFACE-RESULT.json","R03Q-COMPONENT-IMPORT-RESULT.json")]}
        self.registry=dict(registry_raw=reg,registry_sha="e73a0f94f191e03f328167e370560cd0c8d605eddc6f9aefde731bf3884bd921",
            read_asset=lambda p:(ROOT/p).read_bytes(),read_evidence=ev.__getitem__,
            authorize=lambda b:r.load(b)["scope"]=="ADAPTATION_EVALUATION_ONLY")
        self.limits=dict(audio_bytes=65536,audio_frames=16000,response_bytes=65536,calls=1,timeout_seconds=60)
        self.grants=[]
    def auth(self,permission,grant):
        z=r.load(grant);self.grants.append(z)
        return permission==self.permission and z["source_sha256"]==self.source["content_sha256"] and z["route"]==m.ROUTE and z["audio"]["start_frame"]==1000 and z["audio"]["end_frame"]==15000 and z["limits"]==self.limits
    def args(self):
        return (self.path,self.intent,r.sha(self.intent),self.prepared,self.samples,r.sha(self.prepared),1000,15000,self.permission,self.limits)
    def opts(self):
        return dict(registry_args=self.registry,authorize_local=lambda s:s==self.source,authorize_scope=self.auth,
            qualify_recipe=lambda stage,recipe,decision:(stage,recipe,decision)==("semantic","1"*64,"2"*64))
    def test_manual_actual_request_and_candidate_return(self):
        args=self.args();kw=self.opts();b=m.prepare_request(*args,**kw);qh=r.sha(b["request"])
        s=c.load_snapshot(b["snapshot"]);q=r.load(b["request"]);brief=r.load(b["brief"])
        self.assertEqual(q["route"],m.ROUTE)
        self.assertEqual(q["permission_sha256"],r.sha(self.permission))
        self.assertEqual(brief["evidence_scope"],"WHOLE_DECODED_SOURCE_NOT_EXCERPT")
        self.assertEqual({k:r.sha(c.canonical(v)) for k,v in brief["evidence"].items()},
                         {k:v["sha256"] for k,v in s["evidence"].items()})
        self.assertEqual(self.grants[-1]["brief_sha256"],r.sha(b["brief"]))
        self.assertEqual(m.verify_request(b,qh,*args,**kw)["reservation"],"REQUIRED_FROM_P09")
        z=dict(format="audio-kg-r03q-combined-response/1",source_sha256=self.source["content_sha256"],request_sha256=qh,
               audio_access="DECLARED",acceptedClaims=0,components={"sections":dict(status="CANDIDATE",reason=None,items=[dict(text="fixture candidate",evidence=[dict(kind="AUDIO_DECLARED",start_seconds=0,end_seconds=.5)])]),
               "lyrics":dict(status="CANDIDATE",reason=None,items=[dict(text="bad late evidence",evidence=[dict(kind="SUPPLIED",evidence_id="not-supplied")])])})
        raw=c.canonical(z);rh=r.sha(raw)
        auth=lambda s,q,h:(s,q,h)==(self.source["content_sha256"],qh,rh)
        data,roles=m.evidence_payloads(b,raw,qh,rh,*args,authorize_import=auth,**kw)
        self.assertEqual(data["p06-raw"],raw)
        self.assertEqual(r.load(data["p06-child-sections"])["audio_access"],"DECLARED_NOT_INDEPENDENTLY_ATTESTED")
        self.assertEqual(roles["lyrics"]["status"],"FAILED")
        self.assertTrue(all(x["status"]!="AVAILABLE" for x in roles.values()))
        self.assertNotIn("permission",data);self.assertNotIn("audio",data)
        with self.assertRaises(ValueError):m.import_return(b,raw,qh,rh,*args,authorize_import=lambda *a:False,**kw)
    def test_manual_index_actual_readback(self):
        args=self.args();kw=self.opts();b=m.prepare_request(*args,**kw);qh=r.sha(b["request"])
        source=self.source["content_sha256"]
        raw=c.canonical(dict(format="audio-kg-r03q-combined-response/1",source_sha256=source,
            request_sha256=qh,audio_access="DECLARED",acceptedClaims=0,
            components={"sections":dict(status="CANDIDATE",reason=None,items=[
                dict(text="fixture candidate",evidence=[dict(kind="AUDIO_DECLARED",start_seconds=0,end_seconds=.5)])])}))
        rh=r.sha(raw)
        auth=lambda s,q,h:(s,q,h)==(source,qh,rh)
        root=pathlib.Path(self.tmp.name)/"sap";root.mkdir()
        artifacts,roles=m.stage_candidates(root,b,raw,qh,rh,*args,provenance_id="p06-manual-fixture",authorize_import=auth,**kw)
        self.assertTrue({"p06-preflight","p06-scope","p06-raw","p06-child-sections"}<={a["id"] for a in artifacts})
        self.assertNotIn("p06-audio",{a["id"] for a in artifacts})
        with self.assertRaises(ValueError):m.stage_candidates(root,b,raw,qh,rh,*args,provenance_id="p06-manual-fixture",authorize_import=auth,**kw)
        meta=c.canonical(dict(content_sha256=source,title=None,artist=None,language=None))
        (root/"metadata.json").write_bytes(meta)
        artifacts.append(dict(id="metadata",path="metadata.json",bytes=len(meta),sha256=r.sha(meta),
            media_type="application/json",provenance_id="p06-manual-fixture",waveform=None))
        comp={k:dict(status="NOT_RUN",reason="outside fixture scope",artifacts=[]) for k in c.COMPONENTS}
        comp["metadata"]=dict(status="PARTIAL",reason="fixture only",artifacts=["metadata"])
        comp["evidence"]=dict(status="PARTIAL",reason="candidate evidence only",artifacts=[a["id"] for a in artifacts if a["id"]!="metadata"])
        role_rows={k:dict(status="NOT_RUN",reason="not assessed",artifact_id=None,witness_sha256=None) for k in c.ROLES}
        role_rows.update(roles);role_rows["metadata"]=dict(status="PARTIAL",reason="fixture only",artifact_id="metadata",witness_sha256=None)
        profile=c.profile("generation-assets",source,{})
        snap=c.load_snapshot(b["snapshot"])
        report,_,_=m.import_return(b,raw,qh,rh,*args,authorize_import=auth,**kw)
        desc=dict(format="audio-kg-song-asset/1",source=dict(content_sha256=source,bytes=self.source["bytes"],source_ref="fixture",decode_recipe_sha256=snap["recipe_sha256"]),
            timeline=snap["clock"],build=dict(id="0"*64,status="PARTIAL",producer_head="1"*40,
            producer_manifest_sha256=r.sha(report),plan_sha256=qh,profile_sha256=r.sha(c.canonical(profile))),
            rights={k:dict(status="UNKNOWN",receipt_sha256=None) for k in sap.USAGES},components=comp,
            provenance=[dict(id="p06-manual-fixture",method="local manual route synthetic candidate; no provider")],
            artifacts=artifacts,acceptedClaims=0)
        summary=lambda text:dict(summary_md=text,summary_json={})
        sums=dict(package=dict(summary_md="P06 manual route candidate",summary_json={"sap_v2_output":c.output_descriptor(profile,role_rows)}),
            components={k:summary(k) for k in comp},artifacts={a["id"]:summary(a["path"]) for a in artifacts})
        sap.index(root,desc,sums,[],ROOT/"docs/architecture/v020/song-assets")
        index=c.read_indexed_output(root,None)
        self.assertEqual(index["status"],"PARTIAL")
        self.assertEqual(len(index["roles"]),24)
        self.assertTrue(all(v["status"]!="AVAILABLE" for v in index["roles"].values()))
        self.assertEqual(m.read_indexed_candidates(root,b,raw,qh,rh,*args,authorize_import=auth,**kw),(report,roles))
        self.assertIn(b"SAP v2 output coverage",c.render_indexed_manifest(root,None))
        f=root/"evidence/p06-scope.json";original=f.read_bytes();f.write_bytes(original+b"x")
        with self.assertRaises(ValueError):m.read_indexed_candidates(root,b,raw,qh,rh,*args,authorize_import=auth,**kw)
        f.write_bytes(original)
        self.assertEqual(m.read_indexed_candidates(root,b,raw,qh,rh,*args,authorize_import=auth,**kw),(report,roles))
        with self.assertRaises(ValueError):m.read_indexed_candidates(root,b,raw,qh,rh,*args,authorize_import=auth,**dict(kw,authorize_scope=lambda *a:False))
    def test_reject_drift_or_authority(self):
        args=self.args();kw=self.opts();b=m.prepare_request(*args,**kw);qh=r.sha(b["request"])
        for key in ("audio","mapping","brief","prompt","schema","permission","scope","preflight","binding"):
            with self.subTest(key=key),self.assertRaises(ValueError):
                m.verify_request(dict(b,**{key:b[key]+b"x"}),qh,*args,**kw)
        for change in (dict(authorize_scope=lambda *a:False),dict(authorize_local=lambda *a:False),dict(qualify_recipe=lambda *a:False)):
            with self.subTest(change=list(change)),self.assertRaises(ValueError):m.verify_request(b,qh,*args,**dict(kw,**change))
        with self.assertRaises(ValueError):m.prepare_request(*args[:-1],dict(self.limits,calls=2),**kw)
        with self.assertRaises(ValueError):m.prepare_request(*args[:-2],b"other grant",self.limits,**kw)
        self.path.write_bytes(self.path.read_bytes()+b"x")
        with self.assertRaises(ValueError):m.verify_request(b,qh,*args,**kw)
if __name__=="__main__":unittest.main()
