import json,pathlib,unittest
import sap_v2_contract as c
import pipeline_v2_normalize as n
import p08_optional_observation as o
class Optional(unittest.TestCase):
    def setUp(self):
        self.s="a"*64;self.clock=dict(sample_rate_hz=100,frame_count=1000,source_channels=2)
        self.p=dict(format="audio-kg-p08-local-observation/1",source_sha256=self.s,clock=self.clock,clip_sha256="b"*64,
            pcm_sha256="c"*64,mapping_sha256="d"*64,receipt_sha256="e"*64,recipe_sha256="f"*64,method="fixture",
            granularity="INPUT_CHUNK",clip_interval=[100,200],segments=[dict(interval=[100,200],text="candidate",language="my",state="TEXT")],acceptedClaims=0)
    def runp(self,verify=lambda _:True):
        raw=c.canonical(self.p);return o.project(raw,n.sha(raw),self.s,self.clock,verify=verify)
    def test_absent(self):
        self.assertIsNone(o.project(None,None,self.s,self.clock,verify=None))
    def test_chunk_and_abstention(self):
        rec,events=self.runp();x=json.loads(events)
        self.assertEqual((x["value"]["granularity"],x["value"]["alignment"]),("CHUNK","INPUT_CHUNK"))
        self.p["segments"][0].update(text=None,state="NO_TEXT")
        x=json.loads(self.runp()[1]);self.assertEqual(x["value"]["text_state"],"UNANNOTATED")
        self.assertEqual(x["state"],"AMBIGUOUS")
    def test_segment_scope(self):
        self.p["segments"][0]["interval"]=[110,150]
        with self.assertRaisesRegex(ValueError,"segment bounds"):self.runp()
        self.p["granularity"]="DECODER_SEGMENT";self.assertEqual(json.loads(self.runp()[1])["value"]["alignment"],"DECODER_SEGMENT")
        self.p["segments"][0]["interval"]=[90,150]
        with self.assertRaisesRegex(ValueError,"segment bounds"):self.runp()
    def test_authority_and_source(self):
        with self.assertRaisesRegex(ValueError,"mapping authority"):self.runp(verify=lambda _:False)
        self.p["source_sha256"]="0"*64
        with self.assertRaisesRegex(ValueError,"source/granularity"):self.runp()
    def test_no_word_promotion(self):
        self.p["granularity"]="WORD"
        with self.assertRaisesRegex(ValueError,"source/granularity"):self.runp()
    def test_actual_normalizer_integration(self):
        receipt,events=self.runp();rh=n.sha(receipt);eh=n.sha(events)
        schema=(pathlib.Path(__file__).resolve().parents[3]/"docs/architecture/v020/song-assets/records.schema.json").read_bytes()
        row=dict(id="optional",role="lyrics",source_sha256=self.s,clock=self.clock,interval=[100,200],status="PARTIAL",reason="fixture decoder candidate",
            receipt_sha256=rh,payload_sha256=eh,method="fixture",correlation_group="local")
        plan=c.canonical(dict(format="audio-kg-p08-normalization-plan/2",source_sha256=self.s,clock=self.clock,schema_sha256=n.sha(schema),
            observations=[row],selected={"lyrics":["optional"]},alignment=None,preseal=None,numeric=[],historical_text=None,acceptedClaims=0))
        report,files=n.normalize(plan,n.sha(plan),schema,read_blob={rh:receipt,eh:events}.get,authorize=lambda raw:raw==plan,
            verify_receipt=lambda r,a,b:r==row and a==receipt and b==events)
        z=json.loads(report);self.assertEqual(z["roles"]["lyrics"]["status"],"PARTIAL")
        self.assertEqual(z["roles"]["quality"]["status"],"PARTIAL")
        self.assertEqual(json.loads(files["lyrics"])["value"]["alignment"],"INPUT_CHUNK")
if __name__=="__main__":unittest.main()
