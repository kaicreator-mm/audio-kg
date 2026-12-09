import copy,json,unittest
from v02_r2_prompt_compiler import compile_prompt,canonical,sha,FILES,DIMENSIONS,inventory_ids
from v02_r2_evidence_pack import encode
from v02_r2_semantic_exchange import inspect,MODULES
class Compiler(unittest.TestCase):
    def pack(self,peak=1.5):
        clock={"kind":"DECODED_SOURCE_FRAME","interval_semantics":"HALF_OPEN","frame_count":1500,"sample_rate_hz":1000,"source_channels":2}
        t={"clock":clock,"pilot_id":"p","notes":"candidate","event_streams":{k:[] for k in ("activity","beats","chords","notes")},"interval_candidates":[]}
        c,a=encode(t);src="a"*64
        ac={"source_sha256":src,"clock":clock,"one_second_windows":[{"start_frame":0,"end_frame":1000,"rms_dbfs":-10,"sample_peak_dbfs":-1},{"start_frame":1000,"end_frame":1500,"rms_dbfs":-11,"sample_peak_dbfs":-2}],"integrated_lufs":-10,"true_peak_dbtp":peak,"sample_peak_dbfs":-1,"lra_lu":1,"crest_db":10,"rms_dbfs":-11}
        ac["last_partial_window"]=ac["one_second_windows"][-1]
        e={"identity":{"source_sha256":src,"native_clock":clock},"summary":{"E_CLOCK":{},"E_BEATS":{"state":"ABSTAIN"}},"windows":[]}
        kg={"source_sha256":src,"evidence_sha256":"b"*64,"acceptedClaims":0,"dispatch_authorized":False,"dimensions":{k:{"state":"NO_ELIGIBLE_EVIDENCE"} for k in DIMENSIONS},"supplement_pins":{"acoustics_sha256":sha(canonical(ac)),"acoustics_receipt_sha256":"c"*64}}
        routes={k:{"context_state":"NO_ELIGIBLE_EVIDENCE","qualification":"CANDIDATE_ROUTE_NOT_EXECUTED","state":"NO_DETERMINISTIC_ROUTE","capability_ids":[]} for k in DIMENSIONS}
        f=dict(zip(("01_EVIDENCE.json","02_TIMELINE_COMPACT.json","06_MEASURED_ACOUSTICS.json","07_KNOWLEDGE_CONTEXT.json","08_CAPABILITY_ROUTES.json"),map(canonical,(e,c,ac,kg,routes))))
        i={"format":"audio-kg-r2-evidence-pack/1","source_sha256":src,"clock":clock,"pilot_id":"p","acceptedClaims":0,"canonical_import":False,"dispatch_authorized":False,
           "original_evidence_sha256":"b"*64,"acoustics_receipt_sha256":"c"*64,"private_alias_sha256":sha(canonical(a)),"event_counts":{k:0 for k in t["event_streams"]},"interval_candidates":0,
           "acoustic_geometry":{"windows":2,"tail_frames":500},"permission_scope":"SYNTHETIC_TEST_ONLY","files":[{"name":k,"bytes":len(v),"sha256":sha(v)} for k,v in sorted(f.items())]}
        return {"files":f,"index":i,"private_alias":a}
    def compile(self,p=None,**kw):
        p=self.pack() if p is None else p
        return compile_prompt(p,expected_index_sha256=sha(canonical(p["index"])),task_id="test",**kw)
    def text(self,x):return x["files"]["12_PROMPT.txt"].decode()
    def test_determinism(self):
        p=self.pack();x=self.compile(p);self.assertEqual(x,self.compile(p))
        self.assertFalse(x["request"]["dispatch_authorized"])
        self.assertEqual(sha(canonical(x["request"]["anchor"])),x["request"]["request_sha256"])
        self.assertEqual(json.loads(x["files"]["10_RESPONSE_SCHEMA.json"])["properties"]["request_sha256"]["const"],x["request"]["request_sha256"])
        self.assertNotIn("alias-map.json",x["files"])
    def test_audio_unavailable(self):
        x=self.compile(audio_availability="UNAVAILABLE")
        self.assertIn("当前控制器记录音频不可用",self.text(x))
        r=x["request"];a=r["anchor"]
        z={"format":"audio-kg-gemini-semantic-exchange/2","pilot_id":"test","source_sha256":a["source_sha256"],"request_sha256":r["request_sha256"],"status":"BLOCKED_SOURCE_ACCESS",
          "access":{"audio":"NOT_ACCESSED","analyzed_intervals_s":[],"files_read":[],"limitations":["unavailable"]},"model_reported":None,"language":{"language":None,"confidence":"UNASSESSED","notes":""},
          "dimensions":{},"sections":[],"lyrics":[],"adaptation":[],"candidate_relations":[],"conflicts":[],
          "feedback":{k:{"status":"NOT_ASSESSED","items":[],"reason":"no audio"} for k in MODULES},"quality":{"independent_accuracy":"NOT_ASSESSED","rights":"UNKNOWN","acceptedClaims":0,"limitations":[]}}
        raw=canonical(z);inv=json.loads(x["files"]["11_EVIDENCE_INVENTORY.json"])
        self.assertEqual(inspect(raw,task_id="test",source_sha=a["source_sha256"],request_sha=r["request_sha256"],clock=a["clock"],evidence_ids=inventory_ids(inv),expected_sha=sha(raw),max_bytes=a["max_response_bytes"])["findings"],0)
    def test_instrumental(self):
        x=self.compile(instrumental_receipt={"source_sha256":"a"*64,"state":"VERIFIED_INSTRUMENTAL","observation_sha256":"d"*64})
        self.assertIn("已绑定纯器乐观察",self.text(x))
        with self.assertRaises(ValueError):self.compile(instrumental_receipt={"source_sha256":"f"*64,"state":"VERIFIED_INSTRUMENTAL","observation_sha256":"d"*64})
    def test_abstention_and_rhythm(self):
        x=self.text(self.compile())
        for token in ("ABSTAIN","半速/倍速","75%和弦覆盖","4432条边","NOT_ASSESSED"):self.assertIn(token,x)
    def test_peak(self):
        self.assertIn("检测到正峰值异常分支",self.text(self.compile()))
        self.assertNotIn("检测到正峰值异常分支",self.text(self.compile(self.pack(-1))))
    def test_pins(self):
        p=self.pack();p["files"]["01_EVIDENCE.json"]+=b" "
        with self.assertRaisesRegex(ValueError,"file pins"):self.compile(p)
        p=self.pack();p["private_alias"]["aliases"]["A1"]="other"
        with self.assertRaisesRegex(ValueError,"private alias pin"):self.compile(p)
        p=self.pack()
        with self.assertRaisesRegex(ValueError,"index pin"):compile_prompt(p,expected_index_sha256="0"*64,task_id="test")
    def test_budget(self):
        with self.assertRaisesRegex(ValueError,"prompt budget"):self.compile(max_prompt_bytes=4096)
        with self.assertRaisesRegex(ValueError,"compile budget"):self.compile(max_response_bytes=1)
    def test_all_contracts(self):
        p=self.compile();s=self.text(p)
        for k in DIMENSIONS+MODULES:self.assertIn(k,s)
        self.assertNotIn("private/alias",s)
    def test_grouped_inventory(self):
        x=self.compile();inv=json.loads(x["files"]["11_EVIDENCE_INVENTORY.json"])
        self.assertEqual(len(inventory_ids(inv)),8)
        self.assertIn("ACOUSTICS:true_peak_dbtp",inventory_ids(inv))
        inv["reference_groups"]["02_TIMELINE_COMPACT.json"].append("E_CLOCK")
        with self.assertRaisesRegex(ValueError,"reference collision"):inventory_ids(inv)
