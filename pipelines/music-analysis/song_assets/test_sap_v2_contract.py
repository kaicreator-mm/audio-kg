"""S02 scoped actual SQLite and contract fixtures, not real-song qualification."""
import hashlib
import json
import pathlib
import sqlite3
import tempfile
import unittest
import sap_v2_contract as c

H = "1"*64
Q = "2"*64
CLOCK = dict(sample_rate_hz=48000, frame_count=48000, source_channels=2)
DDL = pathlib.Path(__file__).resolve().parents[3]/"docs/architecture/v020/song-assets/manifest-index.sql"


def state(status="NOT_RUN", reason="not produced", aid=None, witness=None):
    return dict(status=status, reason=reason, artifact_id=aid, witness_sha256=witness)


class Test(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = pathlib.Path(tmp.name)
        self.db = sqlite3.connect(self.root/"manifest.sqlite")
        self.addCleanup(self.db.close)
        self.db.executescript(DDL.read_text())
        self.db.execute("insert into package values (1,'audio-kg-song-asset/1',?,1,'private',?,?,?,?,?,?,'PARTIAL',48000,48000,2,null,null,null,'fixture','{}',0)", (H,Q,H,Q,"a"*40,H,Q))
        for k in c.COMPONENTS:
            self.db.execute("insert into component values (?,'NOT_RUN','fixture','{}','not produced')",(k,))
        for k in c.USAGES:
            self.db.execute("insert into rights values (?,'UNKNOWN',null)",(k,))
        self.db.execute("insert into provenance values ('p','fixture','{}')")
        self.db.commit()
        self.rows = {r:state() for r in c.ROLES}
        self.plan = c.profile("analysis",H,{})

    def add_metadata(self):
        path = self.root/"metadata.json"
        path.write_bytes(c.canonical(dict(content_sha256=H)))
        self.db.execute("insert into artifact values (?,?,?,?,?,'p','fixture','{}','{}')",
                        ("m","metadata.json",c.file_sha(path),path.stat().st_size,"application/json"))
        self.db.execute("insert into component_artifact values ('metadata','m')")
        self.db.execute("update component set status='PARTIAL' where key='metadata'")
        self.db.commit()
        self.rows["metadata"] = state("AVAILABLE",None,"m",Q)

    def fitness(self, role, predicate, path, source, clock, witness):
        return (role=="metadata" and predicate=="source_identity" and clock==CLOCK
                and witness==Q and json.loads(path.read_bytes())["content_sha256"]==source)

    def bind(self):
        self.db.execute("update package set summary_json=?", (c.canonical({"sap_v2_output":c.output_descriptor(self.plan,self.rows)}).decode(),))
        self.db.commit()

    def check(self, bind=True, **kwargs):
        if bind:
            self.bind()
        return c.readback(self.root,self.plan,self.rows,self.fitness,**kwargs)

    def test_component_and_layer_coverage(self):
        self.assertEqual(set(c.COMPONENTS),{v[0] for v in c.ROLES.values()})
        self.assertEqual({v[1] for v in c.ROLES.values()},{"L0","L1","L2","L3","L4"})
        self.assertNotIn("embeddings",self.plan["required"])
        self.assertIn("song_knowledge",c.profile("generation-assets",H,{})["required"])

    def test_real_readback_partial_and_unchanged_index(self):
        self.add_metadata()
        self.bind()
        before=c.file_sha(self.root/"manifest.sqlite")
        result=self.check(bind=False)
        self.assertEqual(result["status"],"PARTIAL")
        self.assertNotIn("metadata",result["missing_required"])
        self.assertIn("chords",result["missing_required"])
        self.assertEqual(before,c.file_sha(self.root/"manifest.sqlite"))

    def test_wrong_role_and_tamper(self):
        self.add_metadata()
        self.rows["chords"]=state("AVAILABLE",None,"m",Q)
        with self.assertRaisesRegex(ValueError,"role artifact"): self.check()
        self.rows["chords"]=state()
        (self.root/"metadata.json").write_text("changed")
        with self.assertRaisesRegex(ValueError,"artifact bytes"): self.check()

    def test_missing_reason_and_false_complete(self):
        self.rows["lyrics"]=state(reason="")
        with self.assertRaisesRegex(ValueError,"missing role reason"): self.check()
        self.rows["lyrics"]=state()
        self.db.execute("update package set status='COMPLETE'")
        self.db.commit()
        with self.assertRaisesRegex(ValueError,"false completion"): self.check()

    def test_authority_and_applicability(self):
        with self.assertRaisesRegex(ValueError,"unresolved applicability"):
            c.profile("analysis",H,{"lyrics":Q})
        self.plan=c.profile("analysis",H,{"lyrics":Q},lambda *a:True)
        self.rows["lyrics"]=state("NOT_APPLICABLE","fixture exclusion")
        self.assertNotIn("lyrics",self.check(applicability=lambda *a:True)["missing_required"])
        self.db.execute("update rights set status='PERMITTED',receipt_sha256=? where usage='training'",(Q,))
        self.db.commit()
        with self.assertRaisesRegex(ValueError,"unresolved indexed rights"):
            self.check(applicability=lambda *a:True)

    def test_fitness_required(self):
        self.add_metadata()
        self.bind()
        with self.assertRaisesRegex(ValueError,"fitness unresolved"):
            c.readback(self.root,self.plan,self.rows,None)

    def test_index_descriptor_and_markdown(self):
        self.add_metadata()
        report=self.check()
        md=c.render_role_summary(report)
        self.assertIn(b"metadata (L0): AVAILABLE",md)
        self.assertIn(b"metadata.json",md)
        self.assertIn(b"chords (L2): NOT_RUN",md)
        self.assertEqual(md,c.render_role_summary(self.check(bind=False)))
        self.rows["lyrics"]=state(reason="changed")
        with self.assertRaisesRegex(ValueError,"indexed output descriptor drift"):
            self.check(bind=False)


    def test_both_profiles_complete_then_partial(self):
        # Exercise every required role through the actual persisted index.
        # Role payloads and trusted fitness are scoped synthetic contract fixtures,
        # not proof of actual MIR fitness, waveform alignment or semantic quality.
        for role in sorted(c.PROFILES["generation-assets"]):
            comp,layer,paths,predicate=c.ROLES[role]
            rel=paths[0]
            path=self.root/rel
            path.parent.mkdir(parents=True,exist_ok=True)
            aid=self.db.execute("select id from artifact where path=?",(rel,)).fetchone()
            if aid:
                aid=aid[0]
            else:
                aid=role
                path.write_bytes(c.canonical(dict(source=H,clock=CLOCK,path=rel,fixture=True)))
                self.db.execute("insert into artifact values (?,?,?,?,?,'p','fixture','{}','{}')",
                    (aid,rel,c.file_sha(path),path.stat().st_size,"application/json"))
            self.db.execute("insert or ignore into component_artifact values (?,?)",(comp,aid))
            self.db.execute("update component set status='AVAILABLE' where key=?",(comp,))
            self.rows[role]=state("AVAILABLE",None,aid,c.file_sha(path))
        self.db.commit()
        def fitness(role,predicate,path,source,clock,witness):
            obj=json.loads(path.read_bytes())
            return (obj==dict(source=source,clock=clock,path=path.relative_to(self.root).as_posix(),fixture=True)
                    and predicate==c.ROLES[role][3] and witness==c.file_sha(path))
        for name in c.PROFILES:
            self.plan=c.profile(name,H,{})
            self.bind()
            result=c.read_indexed_output(self.root,fitness)
            self.assertEqual(result["status"],"COMPLETE")
            self.assertEqual(result["missing_required"],[])
            self.assertEqual(len(result["roles"]),24)
        # Same persisted content: missing fitness cannot be treated as available.
        self.rows["song_knowledge"]=state("PARTIAL","missing verified consumer witness","song_knowledge")
        self.bind()
        result=c.read_indexed_output(self.root,fitness)
        self.assertEqual(result["status"],"PARTIAL")
        self.assertEqual(result["missing_required"],["song_knowledge"])
        self.db.execute("update package set status='COMPLETE'")
        self.db.commit()
        with self.assertRaisesRegex(ValueError,"false completion"):
            c.read_indexed_output(self.root,fitness)

    def test_snapshot_and_request(self):
        audio=dict(sha256=H,bytes=128,start_frame=0,end_frame=100,mapping_sha256=Q)
        evidence={"e1":dict(sha256=H,provenance_sha256=Q,locator="metadata.json#/duration")}
        snap=c.snapshot(H,H,CLOCK,Q,audio,evidence,{"harmony":"pending"})
        limits=dict(audio_bytes=1000,audio_frames=100,response_bytes=2000,calls=1,timeout_seconds=60)
        args=(snap,Q,"fixture-route",H,Q,["semantic"],limits,Q)
        with self.assertRaisesRegex(ValueError,"external scope"): c.request(*args,None)
        req=c.request(*args,lambda *a:True)
        self.assertEqual(json.loads(req)["snapshot_sha256"],hashlib.sha256(snap).hexdigest())
        self.assertNotIn(b"build_id",snap)
        supplied={"e1":{"observation_id":"o1","sha256":H}}
        self.assertEqual(c.evidence_map(snap,supplied,{"e2":{"observation_id":"o2","sha256":Q}})["supplied"],supplied)
        with self.assertRaisesRegex(ValueError,"coverage"): c.evidence_map(snap,{},{})

    def test_no_asr_alignment_and_compatibility(self):
        receipt=dict(source_sha256=H,clock=CLOCK,phases={"decode":H,"separation":Q},mapping_sha256=H,receipt_sha256=Q)
        self.assertTrue(c.technical_alignment(receipt,H,CLOCK,{"decode","separation"},lambda r:True))
        with self.assertRaisesRegex(ValueError,"authority"): c.technical_alignment(receipt,H,CLOCK,{"decode","separation"},None)
        with self.assertRaisesRegex(ValueError,"phase scope"): c.technical_alignment(receipt,H,CLOCK,{"decode","separation","stem_prepare"},lambda r:True)
        with self.assertRaisesRegex(ValueError,"frame bounds"): c.bounds(0,48001,CLOCK)
        self.assertEqual(c.compatibility(H,True,None,None),"SUCCESSOR_REQUIRED")
        with self.assertRaisesRegex(ValueError,"unbound"): c.compatibility(H,False,Q,None)
        self.assertEqual(c.compatibility(H,False,Q,lambda *a:True),"IMMUTABLE_EXTENSION")


if __name__=="__main__":
    unittest.main()
