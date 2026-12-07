"""Constructed eligibility controls, no actual permission."""
import unittest
import sap
import d01_eligibility as e
class Eligibility(unittest.TestCase):
    def setUp(self):
        self.blobs={};self.authorized=set()
        self.source="1"*64;self.purpose="TRAINING"
        gp=self.put("GROUP",dict(format="audio-kg-d01-group-receipt/1",source_sha256=self.source,work_family="fixture"))
        self.row=dict(member=dict(source_sha256=self.source,build_id="2"*64,seal_sha256="3"*64),task="NOTE",purpose=self.purpose,group=dict(source_sha256=self.source,work_family="fixture",receipt_sha256=gp),package_rights={"training":"PERMITTED"})
        self.row["id"]=sap.digest(sap.canonical(self.row))
        self.label_fields=dict(format="audio-kg-d01-label-receipt/1",candidate_id=self.row["id"],source_sha256=self.source,purpose=self.purpose,state="INDEPENDENT_VERIFIED")
        lp=self.put("LABEL",self.label_fields);self.label=dict({k:v for k,v in self.label_fields.items() if k!="format"},receipt_sha256=lp)
        self.grant=dict(status="PERMITTED",receipt_sha256=self.put("PACKAGE_TRAINING",dict(fixture="external scoped training receipt")))
        self.fields=dict(format="audio-kg-d01-purpose-receipt/1",candidate_id=self.row["id"],source_sha256=self.source,purpose=self.purpose,source_permission="ALLOWED",label_permission="ALLOWED",label_receipt_sha256=lp,package_receipt_sha256=self.grant["receipt_sha256"])
        self.rights=dict({k:v for k,v in self.fields.items() if k!="format"},receipt_sha256=self.put("PURPOSE",self.fields))
    def put(self,kind,obj):
        raw=sap.canonical(obj);h=sap.digest(raw);self.blobs[h]=raw;self.authorized.add((kind,h));return h
    def call(self,**kw):
        args=dict(row=self.row,label=self.label,rights_receipt=self.rights,package_grant=self.grant,read_receipt=self.blobs.get,verify_receipt=lambda k,h,raw,ctx:(k,h) in self.authorized and ctx["candidate_id"]==self.row["id"]);args.update(kw)
        return e.qualify(**args)
    def test_positive_constructed(self):
        admitted,reasons=self.call();self.assertEqual(reasons,[]);self.assertEqual(admitted["id"],self.row["id"])
    def test_missing_bytes(self):
        del self.blobs[self.label["receipt_sha256"]];self.assertIn("INDEPENDENT_LABEL_UNVERIFIED",self.call()[1])
    def test_tampered_receipt(self):
        self.blobs[self.rights["receipt_sha256"]]=b"changed";self.assertIn("CURRENT_SOURCE_LABEL_RIGHTS_UNVERIFIED",self.call()[1])
    def test_revoked_each_authority(self):
        for kind,h in list(self.authorized):
            self.authorized.remove((kind,h));self.assertIsNone(self.call()[0]);self.authorized.add((kind,h))
    def test_label_scope_mismatch(self):
        fields=dict(self.label_fields,purpose="EVALUATION");h=self.put("LABEL",fields)
        self.assertIn("INDEPENDENT_LABEL_UNVERIFIED",self.call(label=dict(self.label,receipt_sha256=h))[1])
    def test_rights_label_binding(self):
        fields=dict(self.fields,label_receipt_sha256="0"*64);h=self.put("PURPOSE",fields)
        self.assertIn("CURRENT_SOURCE_LABEL_RIGHTS_UNVERIFIED",self.call(rights_receipt=dict(self.rights,label_receipt_sha256="0"*64,receipt_sha256=h))[1])
    def test_unknown_and_denied(self):
        for status in ("UNKNOWN","NOT_PERMITTED","ALLOWED"):
            self.assertIn("PACKAGE_PURPOSE_RIGHTS_NOT_ALLOWED",self.call(package_grant=dict(self.grant,status=status))[1])
    def test_candidate_tamper(self):
        with self.assertRaisesRegex(ValueError,"candidate identity"):self.call(row=dict(self.row,task="F0"))
if __name__=="__main__":unittest.main()
