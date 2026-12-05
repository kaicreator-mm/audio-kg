"""P01 generic planning fixtures. No production authority or dispatch."""
import hashlib
import pathlib
import tempfile
import unittest
import pipeline_v2_intent as p

H="1"*64
Q="2"*64
B=dict(cpu_seconds=300,gpu_seconds=300,storage_bytes=1000000,
       provider_calls=1,provider_timeout_seconds=60)


class Planner(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.file=pathlib.Path(self.tmp.name)/"fixture.raw"
        self.file.write_bytes(b"synthetic audio identity fixture")
        self.h=hashlib.sha256(self.file.read_bytes()).hexdigest()
        self.src=p.source_identity(self.file,self.h,"private-ref",{"work":"declared"})

    def freeze(self,plan=None):
        plan=plan or p.draft(self.src,"generation-assets",B)
        return p.freeze(plan,{s:H for s in plan["stages"]},{s:Q for s in plan["stages"]},
                        {"analysis":H,**({"external_processing":Q} if "semantic" in plan["stages"] else {})},
                        lambda *a:True,lambda *a:True)

    def receipt(self,data,stage,status="DONE"):
        return dict(intent_sha256=hashlib.sha256(data).hexdigest(),stage=stage,
                    recipe_sha256=H,status=status,receipt_sha256=Q)

    def ready(self,data,receipts,verify):
        return p.ready(data,receipts,verify,expected_intent_sha=hashlib.sha256(data).hexdigest())

    def technical_receipts(self,data,receipts,verify):
        return p.technical_receipts(data,receipts,verify,expected_intent_sha=hashlib.sha256(data).hexdigest())

    def test_duplicate_bytes_not_metadata_identity(self):
        other=self.file.with_name("other.raw")
        other.write_bytes(self.file.read_bytes())
        s=p.source_identity(other,self.h,"another-ref",{"work":"other"})
        self.assertEqual(s["content_sha256"],self.src["content_sha256"])
        other.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError,"source bytes"):
            p.source_identity(other,self.h,"another-ref",{"work":"declared"})

    def test_parallel_and_resume(self):
        data=self.freeze()
        self.assertEqual(self.ready(data,{},lambda *a:True),["prepare"])
        receipts={"prepare":self.receipt(data,"prepare")}
        self.assertEqual(self.ready(data,receipts,lambda *a:True),["demucs","mix_cpu","semantic"])
        receipts["demucs"]=self.receipt(data,"demucs")
        self.assertEqual(self.ready(data,receipts,lambda *a:True),["mix_cpu","semantic","stem_cpu"])
        receipts["stem_cpu"]=self.receipt(data,"stem_cpu")
        receipts["semantic"]=self.receipt(data,"semantic","FAILED")
        self.assertEqual(set(self.technical_receipts(data,receipts,lambda *a:True)),set(p.TECHNICAL))
        self.assertEqual(p.load_intent(data)["omitted"],{"local_asr":"NOT_RUN"})

    def test_changed_intent_and_missing_scope(self):
        data=self.freeze()
        changed=self.freeze(p.draft(self.src,"analysis",B))
        self.assertNotEqual(data,changed)
        with self.assertRaisesRegex(ValueError,"invalid stage receipt"):
            self.ready(changed,{"prepare":self.receipt(data,"prepare")},lambda *a:True)
        with self.assertRaisesRegex(ValueError,"missing prerequisite"):
            self.ready(data,{"demucs":self.receipt(data,"demucs")},lambda *a:True)
        with self.assertRaisesRegex(ValueError,"incomplete technical scope"):
            self.technical_receipts(data,{},lambda *a:True)
        with self.assertRaisesRegex(ValueError,"invalid stage receipt"):
            self.ready(data,{"prepare":self.receipt(data,"prepare")},None)

    def test_no_unqualified_recipe_or_rights(self):
        plan=p.draft(self.src,"generation-assets",B)
        pins={s:H for s in plan["stages"]}
        with self.assertRaisesRegex(ValueError,"unqualified recipe"):
            p.freeze(plan,pins,pins,{},None,None)
        with self.assertRaisesRegex(ValueError,"rights scope"):
            p.freeze(plan,pins,pins,{"analysis":H},lambda *a:True,lambda *a:True)
        with self.assertRaisesRegex(ValueError,"unresolved execution right"):
            p.freeze(plan,pins,pins,{"analysis":H,"external_processing":Q},lambda *a:True,None)

    def test_draft_drift_and_external_intent_anchor(self):
        plan=p.draft(self.src,"generation-assets",B)
        pins={stage:H for stage in plan["stages"]}
        plan["profile"]["required"]=[]
        with self.assertRaisesRegex(ValueError,"draft contract drift"):
            p.freeze(plan,pins,pins,{"analysis":H,"external_processing":Q},lambda *a:True,lambda *a:True)
        data=self.freeze()
        with self.assertRaisesRegex(ValueError,"intent anchor"):
            p.ready(data,{},lambda *a:True,expected_intent_sha=Q)

    def test_selected_report_preserves_technical_scope_on_semantic_failure(self):
        import json
        data=self.freeze()
        anchor=hashlib.sha256(data).hexdigest()
        rows={k:self.receipt(data,k) for k in p.TECHNICAL}
        rows["semantic"]=self.receipt(data,"semantic","FAILED")
        args=dict(expected_intent_sha=anchor,reasons={"semantic":"provider timeout"},
                  verify_reason=lambda row,reason:row==rows["semantic"] and reason=="provider timeout")
        raw=p.selected_report(data,rows,lambda row:row==rows[row["stage"]],**args)
        report=p.read_report(raw,hashlib.sha256(raw).hexdigest(),data,lambda row:row==rows[row["stage"]],
                             expected_intent_sha=anchor,verify_reason=args["verify_reason"])
        self.assertTrue(report["technical_scope_complete"])
        self.assertEqual(report["stages"]["local_asr"]["status"],"NOT_RUN")
        self.assertEqual(report["stages"]["semantic"]["status"],"FAILED")
        self.assertEqual(report["stages"]["mix_cpu"]["status"],"READY")
        obj=json.loads(raw);obj["stages"]["semantic"]["status"]="DONE"
        from sap_v2_contract import canonical
        changed=canonical(obj)
        with self.assertRaisesRegex(ValueError,"report scope drift"):
            p.read_report(changed,hashlib.sha256(changed).hexdigest(),data,lambda row:True,
                          expected_intent_sha=anchor,verify_reason=args["verify_reason"])
        with self.assertRaisesRegex(ValueError,"unresolved terminal reason"):
            p.selected_report(data,rows,lambda row:True,expected_intent_sha=anchor,
                              reasons={"semantic":"provider success"},verify_reason=args["verify_reason"])

    def test_failed_prepare_blocks_all_descendants(self):
        import json
        data=self.freeze()
        anchor=hashlib.sha256(data).hexdigest()
        row=self.receipt(data,"prepare","FAILED")
        raw=p.selected_report(data,{"prepare":row},lambda r:r==row,expected_intent_sha=anchor,
                              reasons={"prepare":"decoder failed"},verify_reason=lambda r,s:True)
        report=json.loads(raw)
        self.assertFalse(report["technical_scope_complete"])
        self.assertTrue(all(report["stages"][k]["status"]=="BLOCKED"
                            for k in ("demucs","stem_cpu","mix_cpu","semantic")))
        self.assertEqual(report["stages"]["local_asr"]["status"],"NOT_RUN")

    def test_explicit_cpu_only_partial_scope_and_duration(self):
        import json
        budgets=dict(B,gpu_seconds=0,provider_calls=0,provider_timeout_seconds=0)
        plan=p.draft(self.src,"analysis",budgets,separation=False,semantic=False,duration="long-360")
        data=self.freeze(plan)
        anchor=hashlib.sha256(data).hexdigest()
        self.assertEqual(p.load_intent(data)["duration_profile"]["max_seconds"],360)
        self.assertEqual(set(plan["stages"]),{"prepare","mix_cpu"})
        row=self.receipt(data,"prepare")
        raw=p.selected_report(data,{"prepare":row},lambda r:r==row,expected_intent_sha=anchor)
        report=json.loads(raw)
        self.assertFalse(report["technical_scope_complete"])
        self.assertEqual(report["stages"]["demucs"]["status"],"NOT_RUN")
        self.assertEqual(report["stages"]["stem_cpu"]["status"],"NOT_RUN")
        self.assertEqual(report["stages"]["mix_cpu"]["status"],"READY")
        with self.assertRaisesRegex(ValueError,"shadow budget/dependency"):
            p.draft(self.src,"analysis",budgets,separation=False,semantic=False,local_asr=True)
        with self.assertRaisesRegex(ValueError,"byte limit"):
            p.draft(dict(self.src,bytes=65*1024**2),"analysis",budgets,separation=False,semantic=False)
        plan["duration_profile"]["max_seconds"]=600
        with self.assertRaisesRegex(ValueError,"draft contract drift"):
            self.freeze(plan)

    def test_no_provider_and_optional_asr(self):
        data=self.freeze(p.draft(self.src,"analysis",B,semantic=False,local_asr=True))
        v=p.load_intent(data)
        self.assertEqual(v["omitted"],{"semantic":"NOT_RUN"})
        self.assertEqual(v["stages"]["local_asr"],["stem_cpu"])
        self.assertNotIn("external_processing",v["rights"])

if __name__=="__main__":
    unittest.main()
