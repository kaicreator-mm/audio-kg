"""Pure authorization regression: no source or model execution."""
import json,unittest
import sap_v2_contract as c
from pipeline_v2_normalize import sha
from s03_capacity_authorization import CapacityAuthorization
class Tests(unittest.TestCase):
    def setUp(self):
        self.assets={k:chr(97+i)*64 for i,k in enumerate(("pitch","timbre","notes","activity"))}
        self.m=dict(ordinal=10,limit=1024,parent=dict(source_sha256="1"*64,build_id="2"*64,seal_sha256="3"*64),terminal_sha256="4"*64,result_sha256="5"*64,view_sha256="6"*64)
        self.cfg=dict(format="audio-kg-d03-successor-batch/1",members=[self.m],acceptedClaims=0)
        self.receipt=dict(parent=self.m["parent"],terminal_sha256=self.m["terminal_sha256"],result_sha256=self.m["result_sha256"],view_sha256=self.m["view_sha256"],assets=self.assets,acceptedClaims=0)
        self.make_plan()
    def make_plan(self):
        self.r=c.canonical(self.receipt)
        self.plan=dict(source_sha256=self.m["parent"]["source_sha256"],observations=[dict(role=k,method="E08-D03-RETAINED-AGGREGATE",receipt_sha256=sha(self.r),payload_sha256=h) for k,h in self.assets.items()])
    def auth(self):
        raw=c.canonical(self.plan);ad=c.canonical(self.cfg)
        return CapacityAuthorization(raw,self.r,ad,sha(ad),10)
    def test_valid_and_drift(self):
        a=self.auth();raw=c.canonical(self.plan)
        self.assertTrue(a(raw));self.assertFalse(a(raw+b" "))
        self.assertEqual(a.capacity_scope(self.plan["source_sha256"],sha(raw),{sha(self.r)})["limit"],1024)
        for v in (("0"*64,sha(raw),{sha(self.r)}),(self.plan["source_sha256"],"0"*64,{sha(self.r)}),(self.plan["source_sha256"],sha(raw),{"0"*64})):
            with self.assertRaises(ValueError):a.capacity_scope(*v)
    def test_wrong_pin_and_member(self):
        ad=c.canonical(self.cfg);raw=c.canonical(self.plan)
        for h,n in (("0"*64,10),(sha(ad),11)):
            with self.assertRaises(ValueError):CapacityAuthorization(raw,self.r,ad,h,n)
    def test_duplicates_and_limit(self):
        self.cfg["members"].append(self.m)
        with self.assertRaises(ValueError):self.auth()
        self.cfg["members"].pop();self.m["limit"]=2048
        with self.assertRaises(ValueError):self.auth()
    def test_payload_or_parent_drift(self):
        self.plan["observations"][0]["payload_sha256"]="0"*64
        with self.assertRaises(ValueError):self.auth()
        self.receipt["parent"]=dict(self.m["parent"],seal_sha256="0"*64);self.make_plan()
        with self.assertRaises(ValueError):self.auth()
    def test_producer_consumer_drift(self):
        for k in ("terminal_sha256","result_sha256","view_sha256"):
            old=self.receipt[k];self.receipt[k]="0"*64;self.make_plan()
            with self.assertRaises(ValueError):self.auth()
            self.receipt[k]=old
