"""Actual unified ledger integration, using bounded synthetic local payloads."""
import contextlib
import hashlib
import pathlib
import tempfile
import unittest

import pipeline_v2_intent as p
import pipeline_v2_ledger as ledger
import unified


class Ledger(unittest.TestCase):
    def test_original_ledger_resume_and_tamper(self):
        with tempfile.TemporaryDirectory() as t:
            path=pathlib.Path(t)/"source.bin"
            path.write_bytes(b"synthetic source bytes")
            h=hashlib.sha256(path.read_bytes()).hexdigest()
            src=p.source_identity(path,h,"fixture-source",{})
            draft=p.draft(src,"analysis",dict(cpu_seconds=30,gpu_seconds=30,storage_bytes=10000,
                         provider_calls=0,provider_timeout_seconds=0),semantic=False)
            pins={k:"1"*64 for k in draft["stages"]}
            data=p.freeze(draft,pins,pins,{"analysis":"2"*64},lambda *a:True,lambda *a:True)
            anchor=hashlib.sha256(data).hexdigest()
            calls=[]
            with contextlib.closing(unified.open_db(pathlib.Path(t)/"ledger.sqlite")) as db:
                prior={}
                def verify(row):
                    return row==prior.get(row["stage"])
                def execute(stage,payload):
                    return ledger.execute(db,data,stage,prior,anchor,verify_prior=verify,
                          authorize=lambda *a:True,run=lambda:(calls.append(stage) or payload),
                          validate=lambda v:v==payload)
                a,out=execute("prepare",{"fixture":"decoded"})
                self.assertEqual(out,{"fixture":"decoded"})
                # Same selected stage before prior update: actual cache read, no callback rerun.
                b,_=execute("prepare",{"fixture":"decoded"})
                self.assertEqual(a,b)
                self.assertEqual(calls,["prepare"])
                prior["prepare"]=a
                self.assertEqual(p.ready(data,prior,verify,expected_intent_sha=anchor),["demucs","mix_cpu"])
                d,_=execute("demucs",{"fixture":"stems"})
                prior["demucs"]=d
                s,_=execute("stem_cpu",{"fixture":"features"})
                prior["stem_cpu"]=s
                self.assertEqual(set(p.technical_receipts(data,prior,verify,expected_intent_sha=anchor)),
                                 set(p.TECHNICAL))
                validators={k:lambda v: "fixture" in v for k in prior}
                real_verify=ledger.verified_local_receipts(db,data,prior,anchor,
                                    validators=validators,external_authority=lambda r:r==prior[r["stage"]])
                raw=p.selected_report(data,prior,real_verify,expected_intent_sha=anchor)
                report=p.read_report(raw,hashlib.sha256(raw).hexdigest(),data,real_verify,
                                     expected_intent_sha=anchor)
                self.assertTrue(report["technical_scope_complete"])
                self.assertEqual(report["stages"]["semantic"]["status"],"NOT_RUN")
                forged=dict(prior["prepare"],receipt_sha256="9"*64)
                original=prior["prepare"];prior["prepare"]=forged
                self.assertFalse(real_verify(forged))
                prior["prepare"]=original
                with self.assertRaisesRegex(ValueError,"unresolved external receipt authority"):
                    ledger.verified_local_receipts(db,data,prior,anchor,validators=validators,
                                                  external_authority=None)
                self.assertEqual(db.execute("select count(*) from stage").fetchone()[0],3)
                self.assertEqual(db.execute("select count(*) from stage_origin").fetchone()[0],3)
                self.assertEqual(db.execute("select status from attempt where stage='sap_v2:prepare'").fetchone()[0],"REUSED")
                self.assertEqual(db.execute("select count(*) from completion").fetchone()[0],0)
                # No fabricated output on blocked external authority.
                with self.assertRaisesRegex(ValueError,"stage execution authority"):
                    ledger.execute(db,data,"mix_cpu",prior,anchor,verify_prior=verify,
                          authorize=None,run=lambda:{},validate=lambda v:True)
                # Original readback rejects tampered payload, even though status remains DONE.
                db.execute("update stage set payload='{}' where name='sap_v2:prepare'")
                db.commit()
                with self.assertRaisesRegex(ValueError,"stage integrity drift"):
                    ledger.read_receipt(db,data,"prepare",{},anchor,validate=lambda v:True)
                with self.assertRaisesRegex(ValueError,"stage integrity drift"):
                    real_verify(prior["prepare"])
                with self.assertRaisesRegex(ValueError,"stage integrity drift"):
                    ledger.verified_local_receipts(db,data,prior,anchor,validators=validators,
                                                  external_authority=lambda r:True)


if __name__=="__main__":
    unittest.main()
