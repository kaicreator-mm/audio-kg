import unittest,tempfile,pathlib,json,copy
from .r46_recovery_inspect import inspect,sha

class TestRecovery(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.p=pathlib.Path(self.tmp.name)/"candidate";self.p.mkdir(mode=0o700)
        self.wav=self.p/"candidate.wav";self.wav.write_bytes(b"fixture bytes, not audio")
        self.q=dict(state="COMMITTED_PRIVATE_CANDIDATE",recipe_sha256="r",source_sha256="s",wav_sha256=sha(self.wav.read_bytes()),output_pcm_sha256="p",clock_id="c",rate=44100,frames=44100,channels=2,gain_db=-1.,formal_adoption=False)
        self.rec=self.p/"COMMITTED.json";self.rec.write_text(json.dumps(self.q))
        self.d=dict(state="CONSUMED",run_id="id",outcome=copy.deepcopy(self.q))
        self.g=dict(state="CONSUMED",remaining_candidates=0,claim="x",recipe_sha256="r",dispatch=self.d,destination=str(self.p))
        self.r=dict(state="CONSUMED",task=537,claim="x",recipe_sha256="r",dispatch=copy.deepcopy(self.d),terminal_acceptance="537/1",artifact_receipt_sha256=sha(self.rec.read_bytes()))
        self.l=dict(private_experiment_grants={"MM01":self.g},concurrency=dict(pending_claims=[],completed_claims=[self.r]))
    def check(self,state):
        r=inspect(self.l,"MM01",self.p)
        self.assertEqual(r["state"],state)
        self.assertFalse(r["retry_allowed"]);self.assertFalse(r["mutation_allowed"])
    def inflight(self):
        self.g.update(state="RESERVED",remaining_candidates=1,dispatch=dict(state="IN_FLIGHT",run_id="id"))
        self.r.update(state="RESERVED",dispatch=copy.deepcopy(self.g["dispatch"]))
        self.l["concurrency"]=dict(pending_claims=[self.r],completed_claims=[])
    def test_archive(self):self.check("ARCHIVED_ARTIFACT_MATCH")
    def test_partial(self):
        self.inflight();self.rec.unlink();self.check("HOLD_UNPUBLISHED_ARTIFACT")
    def test_inflight_published(self):
        self.inflight();self.check("HOLD_PUBLISHED_RECONCILIATION")
    def test_missing(self):
        self.rec.unlink();self.wav.unlink();self.p.rmdir();self.check("HOLD_MISSING_COMMITTED_ARTIFACT")
    def test_corrupt(self):
        self.wav.write_bytes(b"changed");self.check("HOLD_ARTIFACT_BINDING")
    def test_unaccepted(self):
        self.l["concurrency"]=dict(pending_claims=[self.r],completed_claims=[]);self.check("HOLD_TERMINAL_ACCEPTANCE_REQUIRED")
    def test_claim_conflict(self):
        self.l["concurrency"]["pending_claims"]=[self.r];self.check("HOLD_CLAIM_BINDING")
    def test_archive_hash(self):
        self.r["artifact_receipt_sha256"]="bad";self.check("HOLD_ARCHIVE_BINDING")
    def test_terminal_mismatch(self):
        self.d["outcome"]["frames"]=1;self.r["dispatch"]=copy.deepcopy(self.d);self.check("HOLD_TERMINAL_BINDING")
    def test_no_mutation(self):
        before=(self.rec.read_bytes(),self.wav.read_bytes(),copy.deepcopy(self.l))
        self.check("ARCHIVED_ARTIFACT_MATCH")
        self.assertEqual(before,(self.rec.read_bytes(),self.wav.read_bytes(),self.l))
if __name__=="__main__":unittest.main(verbosity=2)
