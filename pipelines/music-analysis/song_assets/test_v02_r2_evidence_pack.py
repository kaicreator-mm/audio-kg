import copy,unittest
from v02_r2_evidence_pack import encode,decode,remap,acoustic_geometry,canonical,sha

class Codec(unittest.TestCase):
    def timeline(self):
        c={"kind":"DECODED_SOURCE_FRAME","interval_semantics":"HALF_OPEN","frame_count":2500,"sample_rate_hz":1000,"source_channels":2}
        return {"clock":c,"pilot_id":"test","notes":"candidate only","event_streams":{
            "activity":[{"id":"orig-act","start_frame":0,"end_frame":2500,"start_s":0.0,"end_s":2.5,"state":"TECHNICAL_ESTIMATES_ONLY","track":"mix","flags":[],"value":{"label":None,"rms":0.1}}],
            "beats":[{"id":"orig-beat","start_frame":100,"end_frame":None,"start_s":0.1,"end_s":None,"state":"CANDIDATE","track":"mix","flags":[],"value":{"bar_index":None,"bpm":None,"downbeat":None,"index":1}}],
            "notes":[],"chords":[]},"interval_candidates":[{"id":"orig-int","start_frame":0,"end_frame":2500,"start_s":0.0,"end_s":2.5,"kind":"candidate","state":"ABSTAIN","flags":[]}]}
    def test_roundtrip(self):
        t=self.timeline();c,a=encode(t);self.assertEqual(decode(c,a),t)
        self.assertEqual(canonical(decode(c,a)),canonical(t))
        self.assertEqual(encode(t),(c,a))
    def test_frame_errors(self):
        for k,v in (("end_frame",2501),("start_frame",-1),("end_frame",0),("start_s",0.5)):
            t=self.timeline();t["event_streams"]["activity"][0][k]=v
            with self.assertRaises(ValueError):encode(t)
    def test_duplicate_id(self):
        t=self.timeline();t["interval_candidates"][0]["id"]="orig-act"
        with self.assertRaises(ValueError):encode(t)
    def test_compact_tamper(self):
        c,a=encode(self.timeline());c["events"]["activity"][0][3]=99
        with self.assertRaisesRegex(ValueError,"compact binding"):decode(c,a)
        a["compact_sha256"]=sha(canonical(c))
        with self.assertRaisesRegex(ValueError,"dictionary index"):decode(c,a)
    def test_alias_tamper(self):
        c,a=encode(self.timeline());a["aliases"]["A1"]="wrong"
        with self.assertRaisesRegex(ValueError,"roundtrip digest"):decode(c,a)
    def test_reference_roundtrip(self):
        c,a=encode(self.timeline());m={v:k for k,v in a["aliases"].items()}
        r={"refs":["orig-act","orig-beat","not-orig-act"],"orig-int":"orig-int"}
        self.assertEqual(remap(remap(r,m),a["aliases"]),r)
    def test_tail(self):
        clock=self.timeline()["clock"]
        rows=[dict(start_frame=i*1000,end_frame=min((i+1)*1000,2500),rms_dbfs=-10.0,sample_peak_dbfs=-2.0) for i in range(3)]
        a={"clock":clock,"one_second_windows":rows,"last_partial_window":rows[-1]}
        self.assertEqual(acoustic_geometry(a,clock),{"windows":3,"tail_frames":500})
        bad=copy.deepcopy(a);bad["one_second_windows"][-1]["end_frame"]=2499
        with self.assertRaises(ValueError):acoustic_geometry(bad,clock)
        bad=copy.deepcopy(a);bad["last_partial_window"]=None
        with self.assertRaises(ValueError):acoustic_geometry(bad,clock)
    def test_no_tail(self):
        c=self.timeline()["clock"];c["frame_count"]=1000
        a={"clock":c,"one_second_windows":[dict(start_frame=0,end_frame=1000,rms_dbfs=-10,sample_peak_dbfs=-2)],"last_partial_window":None}
        self.assertEqual(acoustic_geometry(a,c)["tail_frames"],0)

    def test_sap_wrong_terminal(self):
        from v02_r2_evidence_pack import retained_sap_timeline
        with self.assertRaisesRegex(ValueError,"terminal pin"):
            retained_sap_timeline(files={},terminal_raw=b"{}",terminal_sha256="0"*64,expected_source_sha256="a"*64)

    def test_materialize_private_map(self):
        import pathlib,tempfile
        from v02_r2_evidence_pack import materialize
        files={k:b"{}" for k in ("01_EVIDENCE.json","02_TIMELINE_COMPACT.json","06_MEASURED_ACOUSTICS.json","07_KNOWLEDGE_CONTEXT.json","08_CAPABILITY_ROUTES.json")}
        a={"aliases":{}}
        index={"files":[{"name":k,"bytes":len(v),"sha256":sha(v)} for k,v in sorted(files.items())],
               "private_alias_sha256":sha(canonical(a)),"dispatch_authorized":False,"acceptedClaims":0,"canonical_import":False}
        pack={"files":files,"index":index,"private_alias":a}
        with tempfile.TemporaryDirectory() as td:
            p=pathlib.Path(td);materialize(pack,p);materialize(pack,p,verify=True)
            self.assertTrue((p/"private/alias-map.json").is_file())
            self.assertFalse((p/"candidate/alias-map.json").exists())
            (p/"candidate/01_EVIDENCE.json").write_bytes(b"tamper")
            with self.assertRaisesRegex(ValueError,"pack output drift"):materialize(pack,p,verify=True)
