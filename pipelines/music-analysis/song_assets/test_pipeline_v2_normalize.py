import copy,json,pathlib,unittest
import sap_v2_contract as c
import pipeline_v2_normalize as n
class Normalize(unittest.TestCase):
    def setUp(self):
        self.source="a"*64;self.clock=dict(sample_rate_hz=100,frame_count=1000,source_channels=1)
        self.schema=(pathlib.Path(__file__).resolve().parents[3]/"docs/architecture/v020/song-assets/records.schema.json").read_bytes()
        self.blobs={};self.p=dict(format="audio-kg-p08-normalization-plan/1",source_sha256=self.source,clock=self.clock,schema_sha256=n.sha(self.schema),observations=[],selected={},alignment=None,preseal=None,acceptedClaims=0)
    def put(self,raw):
        h=n.sha(raw);self.blobs[h]=raw;return h
    def chord(self,id,label,lo=0,hi=100):
        return dict(record_type="event",id=id,track="mix",kind="chord",start_frame=lo,end_frame=hi,state="CANDIDATE" if label else "AMBIGUOUS",provenance_id="fixture",value=dict(label=label,vocabulary="major-minor-triads",score=None,label_state="LABEL" if label else "AMBIGUOUS"),quality_flags=["NO_INDEPENDENT_REFERENCE"] if label else ["ABSTAINED"])
    def add(self,id,events=None,role="chords",status="PARTIAL",interval=None):
        raw=None if events is None else b"".join(c.canonical(e)+b"\n" for e in events)
        pin=self.put(raw) if raw is not None else None
        receipt=self.put(c.canonical(dict(source_sha256=self.source,id=id,payload_sha256=pin,status=status)))
        row=dict(id=id,role=role,source_sha256=self.source,clock=self.clock,interval=interval or [0,200],status=status,reason="fixture only",receipt_sha256=receipt,payload_sha256=pin,method="fixture-"+id,correlation_group="shared")
        self.p["observations"].append(row);return row
    def args(self):
        return dict(read_blob=self.blobs.get,authorize=lambda _:True,verify_receipt=lambda row,receipt,payload:json.loads(receipt)==dict(source_sha256=row["source_sha256"],id=row["id"],payload_sha256=row["payload_sha256"],status=row["status"]))
    def runplan(self,**kw):
        raw=c.canonical(self.p);return n.normalize(raw,n.sha(raw),self.schema,**dict(self.args(),**kw))
    def test_conflict_and_selected_readback(self):
        a=self.add("a",[self.chord("same","C:maj"),self.chord("abs",None,100,200)])
        self.add("b",[self.chord("same","D:min",50,150)])
        self.add("missing",None,role="lyrics",status="FAILED")
        self.p["selected"]={"chords":["a"]}
        raw,files=self.runplan();z=json.loads(raw)
        self.assertEqual(len(z["conflicts"]),1);self.assertEqual(z["conflicts"][0]["interval"],[50,100])
        self.assertEqual(z["conflicts"][0]["correlation"],"SHARED_GROUP")
        self.assertEqual(z["roles"]["lyrics"]["status"],"FAILED")
        self.assertEqual(z["roles"]["chords"]["event_count"],2)
        self.assertEqual(z["quality"]["production"],"NOT_QUALIFIED")
        self.assertEqual(z["observations"]["b"]["event_count"],1)
        self.assertEqual({x["original_event_id"] for x in z["event_refs"].values()},{"same","abs"})
        plan=c.canonical(self.p)
        self.assertEqual(n.readback(plan,n.sha(plan),self.schema,raw,files,**self.args()),z)
        with self.assertRaisesRegex(ValueError,"readback drift"):n.readback(plan,n.sha(plan),self.schema,raw,dict(files,chords=b"x"),**self.args())
    def test_empty_and_missing_not_promoted(self):
        self.add("empty",[],role="sections");self.p["selected"]={"sections":["empty"]}
        raw,files=self.runplan();z=json.loads(raw)
        self.assertEqual(files["sections"],b"");self.assertEqual(z["roles"]["sections"]["status"],"PARTIAL");self.assertEqual(z["roles"]["beats"]["status"],"NOT_RUN")
    def test_scope_and_selection(self):
        a=self.add("a",[self.chord("a","C:maj",0,201)]);self.p["selected"]={"chords":["a"]}
        with self.assertRaisesRegex(ValueError,"outside observation"):self.runplan()
        self.p["observations"]=[];self.add("fail",None,status="FAILED")
        self.p["selected"]={"chords":["fail"]}
        with self.assertRaisesRegex(ValueError,"invalid selection"):self.runplan()
    def test_authority_and_payload(self):
        a=self.add("a",[self.chord("a","C:maj")])
        with self.assertRaisesRegex(ValueError,"current authority"):self.runplan(authorize=lambda _:False)
        with self.assertRaisesRegex(ValueError,"unresolved receipt"):self.runplan(verify_receipt=lambda *a:False)
        self.blobs[a["payload_sha256"]]=b"wrong"
        with self.assertRaisesRegex(ValueError,"object bytes"):self.runplan()
    def test_preseal_mapping(self):
        a=self.add("a",[self.chord("a","C:maj")]);b=self.add("b",[self.chord("b","D:min")])
        s=c.snapshot("1"*64,self.source,self.clock,"2"*64,dict(sha256="3"*64,bytes=10,start_frame=0,end_frame=200,mapping_sha256="4"*64),
            {"old":dict(sha256=a["payload_sha256"],provenance_sha256="5"*64,locator="old")},{"missing":"not available"})
        self.p["preseal"]=dict(snapshot_sha256=self.put(s),supplied={"old":dict(observation_id="a",sha256=a["payload_sha256"])},later={"new":dict(observation_id="b",sha256=b["payload_sha256"])})
        def verify(row,receipt,payload):
            if row["role"]=="preseal_snapshot":return receipt==s and payload is None
            if row["role"]=="preseal_locator":return row["key"]=="old" and row["original"]==c.load_snapshot(s)["evidence"]["old"] and row["observation"]==a
            return self.args()["verify_receipt"](row,receipt,payload)
        z=json.loads(self.runplan(verify_receipt=verify)[0]);self.assertEqual(set(z["preseal"]["supplied"]),{"old"})
        with self.assertRaisesRegex(ValueError,"preseal authority"):self.runplan(verify_receipt=lambda row,*args:row["role"]!="preseal_snapshot" and verify(row,*args))
        with self.assertRaisesRegex(ValueError,"locator authority"):self.runplan(verify_receipt=lambda row,*args:row["role"]!="preseal_locator" and verify(row,*args))
        self.p["preseal"]["later"]["missing"]=self.p["preseal"]["later"].pop("new")
        with self.assertRaisesRegex(ValueError,"shadows unavailable"):self.runplan(verify_receipt=verify)
        self.p["preseal"]["later"]={};self.p["preseal"]["supplied"]["old"]=dict(observation_id="b",sha256=b["payload_sha256"])
        with self.assertRaisesRegex(ValueError,"supplied evidence drift"):self.runplan(verify_receipt=verify)
    def test_alignment(self):
        mapping=b"native geometry";h=self.put(mapping)
        core=dict(source_sha256=self.source,clock=self.clock,phases={"prepare":"1"*64,"demucs":"2"*64},mapping_sha256=h)
        ar=dict(core,receipt_sha256=n.sha(c.canonical(core)));raw=c.canonical(ar)
        self.p["alignment"]=dict(receipt=ar,mapping_sha256=h,receipt_blob_sha256=self.put(raw))
        self.runplan(verify_receipt=lambda row,receipt,payload:row["role"]=="technical_alignment" and receipt==raw and payload==mapping)
        with self.assertRaisesRegex(ValueError,"alignment authority"):self.runplan(verify_receipt=lambda *a:False)
if __name__=="__main__":unittest.main()
