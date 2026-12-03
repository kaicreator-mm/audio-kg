"""Actual generated synthetic audio / feature / package readback, not song inference."""
import copy,json,pathlib,sqlite3,tempfile,unittest
import numpy as np
import soundfile as sf
import sap
P=pathlib.Path
CONTRACT=P(__file__).resolve().parents[3]/"docs/architecture/v020/song-assets"
def fixture(root,variant=0):
    root.mkdir();(root/"audio").mkdir();(root/"events").mkdir();(root/"features").mkdir();(root/"evidence").mkdir();(root/"assets").mkdir()
    # The source is a known synthetic one-second sine. The four retained
    # waveforms are controlled synthetic test stems, not Demucs estimates.
    source=root.parent/"source.wav";rate=48000;N=rate;S=44100
    if not source.exists():sf.write(source,.1*np.sin(2*np.pi*220*np.arange(N)/rate),rate,subtype="PCM_16")
    source_desc=dict(content_sha256=sap.file_sha(source),bytes=source.stat().st_size,source_ref="synthetic-source.wav",decode_recipe_sha256="1"*64)
    timeline=dict(kind="DECODED_SOURCE_FRAME",sample_rate_hz=rate,frame_count=N,source_channels=1,interval_semantics="HALF_OPEN")
    prof=dict(name="generation-assets",required=sap.PROFILES["generation-assets"],retention="FULL_ALIGNED_STEMS")
    build=dict(id="0"*64,producer_head="2"*40,producer_manifest_sha256="3"*64,profile_sha256=sap.digest(sap.canonical(prof)),status="PARTIAL")
    plan=dict(format="audio-kg-sap-plan/1",canonicalizer="python-json-sorted-v1",source=source_desc,timeline=timeline,producer_head=build["producer_head"],producer_manifest_sha256=build["producer_manifest_sha256"],profile=prof,methods={"synthetic-wave":"4"*64},input_pins={"source":source_desc["content_sha256"]},budgets={"llm_calls":0},renderer="sap-md/1",contract_pins={n:sap.file_sha(CONTRACT/n) for n in ("manifest-index.sql","manifest.schema.json","records.schema.json","song-review.schema.json","creative-adaptation.schema.json")})
    sap.put_json(root/"evidence/build-plan.json",plan);build["plan_sha256"]=sap.file_sha(root/"evidence/build-plan.json")
    prov=dict(id="p",method="synthetic-fixture",producer_manifest_sha256=None,model_checkpoint_sha256=None,config_sha256="4"*64,input_sha256=[source_desc["content_sha256"]],historical_stage=None,external_receipt_sha256=None)
    desc=dict(format="audio-kg-song-asset/1",source=source_desc,build=build,timeline=timeline,rights={u:dict(status="UNKNOWN",receipt_sha256=None) for u in sap.USAGES},components={k:dict(status="NOT_RUN",artifacts=[],reason="fixture does not implement this component") for k in sap.COMPONENTS},provenance=[prov],artifacts=[],acceptedClaims=0)
    summaries=dict(package=dict(summary_md="Synthetic fixture "+str(variant),summary_json={"variant":variant}),components={},artifacts={})
    def add(aid,rel,k,w=None):
        p=root/rel;mime={".wav":"audio/wav",".flac":"audio/flac",".json":"application/json",".jsonl":"application/x-ndjson",".npz":"application/x-npz"}[p.suffix]
        desc["artifacts"].append(dict(id=aid,path=rel,sha256=sap.file_sha(p),bytes=p.stat().st_size,media_type=mime,provenance_id="p",waveform=w))
        c=desc["components"][k];c.update(status="PARTIAL",reason="synthetic scoped output");c["artifacts"].append(aid)
        summaries["artifacts"][aid]=dict(summary_md="Synthetic "+aid,summary_json={"kind":k})
    for i,t in enumerate(sorted(sap.TRACKS)):
        rel="audio/"+t+".flac";sf.write(root/rel,.05*np.sin(2*np.pi*(220+i*110)*np.arange(S)/S),S,subtype="PCM_24")
        add(t,rel,"stems",dict(track=t,sample_rate_hz=S,channels=1,frame_count=S,encoding="PCM_S24",mapping="ALIGNED_FULL",recipe_sha256="4"*64))
    desc["components"]["stems"].update(status="AVAILABLE",reason=None)
    arr={"frame":np.array([100,200,300],np.int64),"hz":np.array([220,0,220],np.float32),"valid":np.array([True,False,True]),"rms":np.array([.05,.0,.05],np.float32)}
    np.savez(root/"features/pitch.npz",**arr)
    meta=dict(content_sha256=source_desc["content_sha256"],title="Synthetic source",language=None,features={"pitch":{"arrays":{k:dict(shape=list(v.shape),dtype=str(v.dtype),unit={"frame":"source-frame","hz":"Hz","valid":"boolean","rms":"linear"}[k],axes=["time"]) for k,v in arr.items()}}})
    sap.put_json(root/"metadata.json",meta);sap.put_json(root/"quality.json",dict(synthetic=True,limitations=["not a real song"]))
    add("metadata","metadata.json","metadata");add("quality","quality.json","metadata");desc["components"]["metadata"].update(status="AVAILABLE",reason=None)
    add("plan","evidence/build-plan.json","evidence");add("pitch","features/pitch.npz","melody")
    beat=dict(record_type="event",id="beat-1",track="mix",kind="beat",start_frame=24000,end_frame=None,state="CANDIDATE",provenance_id="p",value=dict(index=0,downbeat=None,bar_index=None,bpm=120),quality_flags=[])
    (root/"events/beats.jsonl").write_bytes(sap.canonical(beat)+b"\n");add("beat","events/beats.jsonl","rhythm");desc["components"]["rhythm"].update(status="AVAILABLE",reason=None)
    clip=dict(record_type="interval_asset",id="clip-1",kind="VOCAL_REFERENCE",track="vocals",source_artifact_ids=["vocals"],start_frame=4800,end_frame=9600,recipe=dict(operation="SLICE",recipe_sha256="4"*64),state="CANDIDATE",provenance_id="p",quality=dict(status="UNASSESSED",flags=["SYNTHETIC"],scores=dict(voiced_fraction=None,clip_fraction=None,residual_accompaniment=None)))
    (root/"assets/intervals.jsonl").write_bytes(sap.canonical(clip)+b"\n");add("intervals","assets/intervals.jsonl","intervals");desc["components"]["intervals"].update(status="AVAILABLE",reason=None)
    for k,c in desc["components"].items():summaries["components"][k]=dict(summary_md=c["status"]+" fixture",summary_json={"artifact_count":len(c["artifacts"])})
    parts=[dict(id="ref",component_key="intervals",artifact_id="intervals",label="Synthetic vocal reference",kind="VOCAL_REFERENCE",start_frame=4800,end_frame=9600,locator_json=dict(kind="record",id="clip-1"),summary_md="One tenth second",summary_json={},state="CANDIDATE")]
    return desc,summaries,parts
class Test(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.base=P(self.tmp.name);self.dest=self.base/"published"
    def tearDown(self):self.tmp.cleanup()
    def make(self,name="stage",variant=0):
        p=self.base/name;return p,fixture(p,variant)
    def test_real_pack_and_query(self):
        p,(d,s,a)=self.make();final=sap.publish(p,self.dest,d,s,a,CONTRACT,source_path=self.base/"source.wav");bid=sap.verify(final)
        db=sap.ro(final/"manifest.sqlite")
        try:
            self.assertEqual(db.execute("select count(*) from component").fetchone()[0],16)
            self.assertEqual(db.execute("select count(*) from rights").fetchone()[0],7)
            self.assertEqual(db.execute("select status from package").fetchone()[0],"PARTIAL")
            row=db.execute("select start_frame,end_frame from part where id='ref'").fetchone()
            self.assertEqual(tuple(row),(4800,9600))
        finally:db.close()
        start,end=sap.map_interval(*row,48000,48000,44100,44100)
        with sf.SoundFile(final/"audio/vocals.flac") as f:f.seek(start);y=f.read(end-start)
        self.assertEqual(len(y),4410);self.assertTrue(np.isfinite(y).all())
        self.assertEqual(bid,final.name);self.assertFalse(p.exists())
        self.assertIn("audio/vocals.flac",(final/"manifest.md").read_text())
        self.assertIn("Title: Synthetic source",(final/"manifest.md").read_text())
    def test_same_plan_different_result_and_reuse(self):
        p,(d,s,a)=self.make("one");x=sap.publish(p,self.dest,d,s,a,CONTRACT,source_path=self.base/"source.wav")
        # Reuse byte-identical NPZ and files from old package to avoid file
        # container timestamp noise; change only logical summary.
        import shutil
        p=self.base/"two";shutil.copytree(x,p,ignore=shutil.ignore_patterns(*sap.ENTRIES))
        y=sap.publish(p,self.dest,d,s,a,CONTRACT,source_path=self.base/"source.wav");self.assertEqual(x,y)
        s=copy.deepcopy(s);s["package"]["summary_md"]="Changed result summary"
        p=self.base/"three";shutil.copytree(x,p,ignore=shutil.ignore_patterns(*sap.ENTRIES))
        z=sap.publish(p,self.dest,d,s,a,CONTRACT,source_path=self.base/"source.wav");self.assertNotEqual(x,z)
        self.assertEqual(sap.read_json(x/"seal.json")["plan_sha256"],sap.read_json(z/"seal.json")["plan_sha256"])
    def test_reject_wrong_bounds_and_missing_permission(self):
        p,(d,s,a)=self.make();a[0]["end_frame"]=99999
        with self.assertRaises(ValueError):sap.validate(p,d,s,a,CONTRACT,source_path=self.base/"source.wav")
        a[0]["end_frame"]=9600;d["rights"]["training"]={"status":"PERMITTED","receipt_sha256":"5"*64}
        with self.assertRaisesRegex(ValueError,"unresolved permission"):sap.validate(p,d,s,a,CONTRACT,source_path=self.base/"source.wav")
    def test_reject_false_complete(self):
        p,(d,s,a)=self.make();d["build"]["status"]="COMPLETE"
        with self.assertRaisesRegex(ValueError,"false package completion"):sap.validate(p,d,s,a,CONTRACT,source_path=self.base/"source.wav")
    def test_tamper_and_unindexed(self):
        p,(d,s,a)=self.make();(p/"unexpected").write_text("oops")
        with self.assertRaisesRegex(ValueError,"unindexed"):sap.validate(p,d,s,a,CONTRACT,source_path=self.base/"source.wav")
        (p/"unexpected").unlink();final=sap.publish(p,self.dest,d,s,a,CONTRACT,source_path=self.base/"source.wav")
        (final/"manifest.md").write_text("tampered")
        with self.assertRaisesRegex(ValueError,"markdown mismatch"):sap.verify(final)
    def test_reject_source_summary_and_role_drift(self):
        p,(d,s,a)=self.make();wrong=self.base/"wrong.wav";wrong.write_bytes(b"wrong")
        with self.assertRaisesRegex(ValueError,"original source bytes"):sap.validate(p,d,s,a,CONTRACT,source_path=wrong)
        s["components"]["stems"]["summary_json"]["artifact_count"]=99
        with self.assertRaisesRegex(ValueError,"summary artifact count"):sap.validate(p,d,s,a,CONTRACT,source_path=self.base/"source.wav")
        s["components"]["stems"]["summary_json"]["artifact_count"]=4
        a[0]["kind"]="DRUM_LOOP"
        with self.assertRaisesRegex(ValueError,"record locator kind/state"):sap.validate(p,d,s,a,CONTRACT,source_path=self.base/"source.wav")
    def test_clock(self):
        self.assertEqual(sap.mapped(1,2,1),0);self.assertEqual(sap.mapped(3,2,1),2)
        with self.assertRaises(ValueError):sap.map_interval(0,1,48000,48000,44100//2,22050)
if __name__=="__main__":unittest.main()
