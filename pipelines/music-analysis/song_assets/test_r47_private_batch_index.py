import copy,hashlib,json,pathlib,tempfile,unittest
from .r47_private_batch_index import build_index,publish_index,canonical
class TestBatch(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.p=pathlib.Path(self.tmp.name)
        self.l={"state":"ACTIVE","execution_revision":{"id":"V02-R4.7"},"concurrency":{"pending_claims":[{"task":540,"claim":"R47-G1-U05-540-01","state":"CLAIMED","base":"v"}],"completed_claims":[]},"integration_receipts":[{"task":i,"head":"v"} for i in (534,535,537,539)],"private_experiment_grants":{}}
        self.m={"sources":[]};self.paths={}
        for sid in ("MM01","MM02"):
            root=self.p/sid;root.mkdir(mode=0o700);dest=root/"candidate";dest.mkdir(mode=0o700)
            source=root/"original.m4a";source.write_bytes(sid.encode());self.paths[sid]=source
            sh=hashlib.sha256(source.read_bytes()).hexdigest();wav=dest/"candidate.wav";wav.write_bytes(b"fixture")
            wh=hashlib.sha256(wav.read_bytes()).hexdigest()
            s=dict(id=sid,sha256=sh,pcm_sha256="p",clock_id="c",rate=44100,frames=44100,channels=2,rights="OWNER_AUTHORIZED_CONDITIONAL_PRIVATE_RESEARCH_DERIVATIVE",distribution=False,training=False,reference_use=False,candidate_route="E08_LINKED_UNIFORM_GAIN",original_protected=[[0,44100]],max_cut_db=3,ceiling_db=-1,third_party_license="NOT_INDEPENDENTLY_CERTIFIED")
            o=dict(state="COMMITTED_PRIVATE_CANDIDATE",recipe_sha256="r"+sid,source_sha256=sh,wav_sha256=wh,output_pcm_sha256="q",clock_id="c",rate=44100,frames=44100,channels=2,gain_db=-1.3,input_peak=0,output_peak=-1.3,input_lufs=-12,output_lufs=-13.3)
            marker=dest/"COMMITTED.json";marker.write_text(json.dumps(dict(o,formal_adoption=False)))
            d=dict(state="CONSUMED",run_id=sid,outcome=o)
            g=dict(state="CONSUMED",remaining_candidates=0,claim=sid,recipe_sha256="r"+sid,dispatch=d,destination=str(dest))
            self.l["private_experiment_grants"][sid]=g
            self.l["concurrency"]["completed_claims"].append(dict(task=537,state="CONSUMED",claim=sid,recipe_sha256="r"+sid,dispatch=copy.deepcopy(d),terminal_acceptance="537/1",artifact_receipt_sha256=hashlib.sha256(marker.read_bytes()).hexdigest()))
            self.m["sources"].append(s)
    def build(self):return build_index(self.l,self.m,control_head="c",version_head="v",source_paths=self.paths)
    def test_batch(self):
        r=self.build();self.assertEqual(r["existing_candidates"],2);self.assertEqual(r["new_renders"],0);self.assertFalse(r["execution_authority"])
    def test_source_drift(self):
        self.paths["MM01"].write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError,"SOURCE_HASH"): self.build()
    def test_consumed_required(self):
        self.l["private_experiment_grants"]["MM01"]["state"]="RESERVED"
        with self.assertRaisesRegex(ValueError,"CONSUMED_ONLY"): self.build()
    def test_rights(self):
        self.m["sources"][0]["distribution"]=True
        with self.assertRaisesRegex(ValueError,"RIGHTS"): self.build()
    def test_archive_drift(self):
        (self.p/"MM02/candidate/candidate.wav").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError,"ARCHIVE"): self.build()
    def test_clock(self):
        self.m["sources"][0]["clock_id"]="different"
        with self.assertRaisesRegex(ValueError,"NATIVE_BINDING"): self.build()
    def test_claim(self):
        self.l["concurrency"]["pending_claims"]=[]
        with self.assertRaisesRegex(ValueError,"CLAIM"): self.build()
    def test_publish(self):
        p=self.p/"u05-batch-540.json";r=self.build()
        self.assertEqual(publish_index(p,r)[0],"PUBLISHED_PRIVATE_INDEX")
        self.assertEqual(publish_index(p,r)[0],"EXISTING_EXACT_INDEX")
        self.assertEqual(p.read_bytes(),canonical(r))
        with self.assertRaisesRegex(ValueError,"EXISTING_INDEX_MISMATCH"):publish_index(p,dict(r,task=1))
        self.assertEqual(p.read_bytes(),canonical(r))
