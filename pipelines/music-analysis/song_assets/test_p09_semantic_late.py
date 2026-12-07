"""Actual P02 -> P08 -> sealed parent -> late P06 evidence successor."""
import json,pathlib,sqlite3,unittest
import sap
import sap_v2_contract as c
import pipeline_v2_normalize as n
import p08_staged_output as p08
import s04_publication as pub
import s03_indexed_successor as s03
import pipeline_v2_trial_budget as b
import p09_semantic_late as late
import catalog
import p09_delivery_controller as controller
from source_clock import NativeClock
from test_p09_semantic_reservation import SemanticReservation

class Late(SemanticReservation):
    def test_late_return_publication(self):
        contract=pathlib.Path(__file__).resolve().parents[3]/"docs/architecture/v020/song-assets"
        schema=(contract/"records.schema.json").read_bytes()
        z=json.loads(self.prepared);clock=z["clock"];source=self.source["content_sha256"]
        native=NativeClock.restore(self.path,z["native"],self.samples,authorize=lambda r:r==z["native"])
        # Actual native candidate beat data; fixed fixture, not music truth.
        event=dict(record_type="event",id="beat-0",track="mix",kind="beat",start_frame=1000,end_frame=None,state="CANDIDATE",provenance_id="fixture",value=dict(index=0,downbeat=None,bar_index=None,bpm=None),quality_flags=[])
        payload=c.canonical(event)+b"\n";rec=c.canonical({"fixture":"native beat"})
        ph=self.put(payload);rh=self.put(rec)
        obs=dict(id="beats",role="beats",source_sha256=source,clock=clock,interval=[0,16000],status="PARTIAL",reason="fixture",receipt_sha256=rh,payload_sha256=ph,method="fixture",correlation_group="fixture")
        plan=c.canonical(dict(format="audio-kg-p08-normalization-plan/2",source_sha256=source,clock=clock,schema_sha256=b.sha(schema),observations=[obs],selected={"beats":["beats"]},alignment=None,preseal=None,numeric=[],historical_text=None,acceptedClaims=0))
        kw=dict(read_blob=self.blobs.get,authorize=lambda x:x==plan,verify_receipt=lambda row,a,d:(row,a,d)==(obs,rec,payload))
        report,files=n.normalize(plan,b.sha(plan),schema,**kw)
        stage=self.root/"native";stage.mkdir();out=self.root/"published";out.mkdir()
        pm=c.canonical(dict(format="audio-kg-p08-producer/1",head="a"*40,assets={"fixture":"a"*64},acceptedClaims=0))
        res=p08.stage(stage,self.path,native,contract,plan,b.sha(plan),report,files,producer_head="a"*40,producer_manifest=pm,**kw)
        pins={k:res[k] for k in ("build_id","manifest_sqlite_sha256","manifest_md_sha256")}
        parent,seal=pub.publish(stage,out,pins,verify_stage=lambda p,e:p==stage and e==pins and p08.readback(stage,plan,b.sha(plan),report,files,schema,**kw)==res)
        anchor=seal["seal_sha256"];before={p:c.file_sha(parent/p) for p in sap.inventory(parent)}
        binding,r,new=self.reserve_sem(b.sha(self.pr));self.assertTrue(new)
        response=c.canonical(dict(format="audio-kg-r03q-combined-response/1",source_sha256=source,request_sha256=self.qh,audio_access="DECLARED",acceptedClaims=0,components={"sections":dict(status="CANDIDATE",reason=None,items=[dict(text="fixture candidate",evidence=[dict(kind="AUDIO_DECLARED",start_seconds=0,end_seconds=.5)])]),"lyrics":dict(status="CANDIDATE",reason=None,items=[dict(text="bad evidence",evidence=[dict(kind="SUPPLIED",evidence_id="not-supplied")])])}))
        response_sha=b.sha(response);child=self.children["semantic"];ident=b.sha(c.canonical(binding))
        evidence=self.put(c.canonical(dict(format="audio-kg-p09-semantic-return/1",binding_sha256=ident,request_sha256=self.qh,response_sha256=response_sha)))
        def consume(**over):
            opts=dict(self.options,read_blob=self.blobs.get,admit_arm=self.admit["admit_arm"],admit_child=self.admit["admit_child"],verify_prepare=self.verify,verify_terminal=lambda v:v==terminal,authorize_import=lambda s,q,h:(s,q,h)==(source,self.qh,response_sha))
            opts.update(over)
            return late.consume(self.db,self.arm,self.anchor,child,b.sha(child),self.bundle,self.qh,response,response_sha,*self.args(),**opts)
        with self.assertRaisesRegex(ValueError,"not DONE"):consume(verify_terminal=lambda _:True)
        terminal=b.finish(self.db,self.arm,self.anchor,self.path,ident,b.sha(r),"DONE",dict(self.cost,output_bytes=len(response)),evidence,read_blob=self.blobs.get,admit_arm=self.admit["admit_arm"],verify_terminal=lambda _:True)
        data,objects=consume()
        self.assertEqual(data["roles"]["lyrics"]["status"],"FAILED");self.assertEqual(data["roles"]["sections"]["status"],"PARTIAL")
        self.assertNotIn("p06-audio",objects)
        with self.assertRaisesRegex(ValueError,"terminal authority"):consume(verify_terminal=lambda _:False)
        with self.assertRaises(ValueError):consume(authorize_import=lambda *a:False)
        with self.assertRaises(ValueError):consume(authorize_scope=lambda *a:False)
        auth=lambda p,h:(p,h)==(parent,anchor)
        prod=c.canonical(dict(format="audio-kg-p09-semantic-producer/1",head="b"*40,assets={"fixture":"b"*64},acceptedClaims=0))
        dest=self.root/"late";dest.mkdir()
        args=dict(authorize_parent=auth,consume_current=consume)
        expected=late.stage(parent,anchor,dest,self.path,native,contract,prod,**args)
        def reopen(**over):return late.readback(parent,anchor,dest,contract,prod,**dict(args,**over))
        self.assertEqual(reopen(),expected)
        with self.assertRaisesRegex(ValueError,"parent authority"):reopen(authorize_parent=lambda *a:False)
        final,receipt=pub.publish(dest,out,expected,verify_stage=lambda p,e:p==dest and e==expected and reopen()==expected)
        self.assertNotEqual(receipt["build_id"],seal["build_id"])
        self.assertEqual(pub.publish(dest,out,expected,verify_stage=lambda p,e:p==dest and e==expected and reopen()==expected),(final,receipt))
        self.assertEqual(before,{p:c.file_sha(parent/p) for p in sap.inventory(parent)})
        a=s03.parent_snapshot(parent);q=s03.parent_snapshot(final)
        self.assertEqual(a["part"],q["part"]);self.assertEqual(a["rights"],q["rights"])
        self.assertEqual(a["package"][0]["summary_json"]["sap_v2_output"],q["package"][0]["summary_json"]["sap_v2_output"])
        actual={x["id"]:x for x in q["artifact"]}
        self.assertTrue(all(actual[v["id"]]==v for v in a["artifact"] if v["id"]!="build-plan"))
        # Simulate retirement after publish and before catalog registration.
        # The real controller must recover the exact existing successor.
        auth_result=lambda s,bid,h:(s,bid,h)==(source,seal["build_id"],anchor)
        self.assertEqual(controller.open_native(self.root,seal,authorize=auth_result)["status"],"PARTIAL")
        with self.assertRaises(ValueError):controller.open_native(self.root,seal,authorize=lambda *a:False)
        with self.assertRaises(ValueError):controller.continue_late(self.root,seal,self.path,native,contract,prod,authorize=auth_result,consume_current=lambda:consume(authorize_import=lambda *a:False))
        self.assertFalse((self.root/"catalog.sqlite").exists())
        self.assertEqual(controller.continue_late(self.root,seal,self.path,native,contract,prod,authorize=auth_result,consume_current=consume),receipt)
        self.assertEqual(controller.continue_late(self.root,seal,self.path,native,contract,prod,authorize=auth_result,consume_current=consume),receipt)
        self.assertEqual(before,{p:c.file_sha(parent/p) for p in sap.inventory(parent)})
        db=sqlite3.connect(self.root/"catalog.sqlite")
        try:
            self.assertEqual(len(catalog.reconcile(db,out)),2)
            self.assertEqual(db.execute("SELECT count(*) FROM sap_build").fetchone()[0],2)
        finally:db.close()
        f=dest/"evidence/p06-raw.json";f.write_bytes(f.read_bytes()+b"x")
        with self.assertRaisesRegex(ValueError,"successor bytes"):reopen()
        self.assertEqual(sap.verify(final,receipt["seal_sha256"]),receipt["build_id"])
        self.assertEqual(self.db.execute("SELECT count(*) FROM sap_v2_trial_reservation WHERE arm=?",(self.anchor,)).fetchone()[0],2)
if __name__=="__main__":unittest.main()
