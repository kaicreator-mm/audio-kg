"""Actual CPU producer observations and controlled waveform fixture; no GPU."""
import pathlib,tempfile,unittest,sys,sqlite3
import numpy as np
import soundfile as sf
P=pathlib.Path
sys.path.insert(0,str(P(__file__).resolve().parents[1]))
import acoustic,features,unified,sap,projection
CONTRACT=P(__file__).resolve().parents[3]/"docs/architecture/v020/song-assets"

class TestProjection(unittest.TestCase):
    def test_native_partial_package_and_render(self):
        with tempfile.TemporaryDirectory() as td:
            root=P(td);sr=44100;N=sr*4;t=np.arange(N)/sr
            stems={}
            for i,k in enumerate(sorted(sap.TRACKS)):
                p=root/(k+".wav")
                sf.write(p,.06*np.sin(2*np.pi*(110+55*i)*t)*(0.7+0.3*np.cos(2*np.pi*2*t)),sr,subtype="PCM_24")
                stems[k]=p
            source=root/"source.wav";sf.write(source,sum(sf.read(p)[0] for p in stems.values()),sr,subtype="PCM_24")
            h=sap.file_sha(source);db=unified.open_db(root/"observations.sqlite")
            ids={};cfg={"fixture":"controlled PCM signals; no model inference"}
            try:
                for n,fn in [("acoustic",lambda:features.basic(source)),("harmony_structure",lambda:features.harmonic_structure(source)),("production",lambda:features.production(source)),("separation",lambda:{"status":"CONTROLLED_SYNTHETIC_STEMS","stems":{k:sap.file_sha(p) for k,p in stems.items()},"duration_s":4.0}),("arrangement",lambda:features.arrangement(stems)),("vocal_pitch",lambda:features.pitch(stems["vocals"]))]:
                    _,ids[n]=unified.stage(db,"fixture",h,n,cfg,fn)
                stages=projection.NativeStages(db,h,ids,unified.identity)
                b=projection.Builder(root/"staging",source,"controlled-fixture",CONTRACT,"1"*40,sap.file_sha(P(unified.__file__).parent/"SHA256SUMS"),stages)
                b.retain(stems,{"kind":"CONTROLLED_SYNTHETIC_FULL_ALIGNMENT","source_sha256":h,"stems":{k:sap.file_sha(p) for k,p in stems.items()}});b.project();b.vocal_material()
                result=b.finish(root/"published")
                self.assertEqual(sap.verify(result),result.name)
                index=sap.ro(result/"manifest.sqlite")
                try:
                    rows=dict(index.execute("select key,status from component"))
                    self.assertEqual(rows["stems"],"AVAILABLE")
                    self.assertEqual(rows["semantic"],"PARTIAL")
                    self.assertEqual(rows["lyrics"],"NOT_RUN")
                    self.assertEqual(index.execute("select status from package").fetchone()[0],"PARTIAL")
                    part=index.execute("select id from part where component_key='intervals' and kind='VOCAL_REFERENCE' order by id").fetchone()[0]
                    self.assertGreater(index.execute("select count(*) from artifact").fetchone()[0],10)
                finally:index.close()
                y,S=projection.read_interval(result,part);self.assertEqual(S,sr);self.assertEqual(y.shape,(sr,1))
                self.assertTrue(np.isfinite(y).all())
                import control_view
                seal=sap.file_sha(result/"seal.json")
                controls=control_view.read_controls(result,seal)
                self.assertEqual(controls["sample_rate_hz"],sr)
                self.assertEqual(controls["source_frame_count"],N)
                self.assertGreater(controls["event_count"],0)
                self.assertTrue(controls["events"]["note"]["records"])
                self.assertEqual(controls["use_scope"],"INTERNAL_ANALYSIS_ONLY_NOT_GENERATION_EXPORT")
                self.assertEqual(controls["build_id"],result.name)
                self.assertNotIn("stem_activity",controls)
                fine=control_view.read_controls(result,seal,start_frame=sr//2,end_frame=sr+sr//2,stem_window_seconds=1)["stem_activity"]
                self.assertEqual(fine["window_count"],8)
                self.assertEqual(fine["availability"],"PRESENT")
                self.assertEqual([(z["start_frame"],z["end_frame"]) for z in fine["tracks"]["vocals"]["windows"]],[(0,sr),(sr,2*sr)])
                coarse=control_view.read_controls(result,seal,stem_window_seconds=4)["stem_activity"]
                self.assertEqual(coarse["window_count"],4)
                self.assertIn("boundary_candidates",coarse)
                with self.assertRaises(ValueError):control_view.read_controls(result,seal,stem_window_seconds=2)
                with self.assertRaises(ValueError):control_view.read_controls(result,seal,max_events=controls["event_count"],stem_window_seconds=1)
                narrow=control_view.read_controls(result,seal,start_frame=sr,end_frame=sr*2)
                for v in narrow["events"].values():
                    for rec in v["records"]:
                        self.assertTrue(sr<=rec["start_frame"]<2*sr if rec["end_frame"] is None else rec["start_frame"]<2*sr and rec["end_frame"]>sr)
                with self.assertRaises(ValueError):control_view.read_controls(result,"0"*64)
                with self.assertRaises(ValueError):control_view.read_controls(result,seal,max_events=1)
                links=sap.read_json(result/"evidence/stage-links.json")
                self.assertEqual(len(links["stages"]),6)
                brief=sap.read_json(result/"evidence/evidence-brief.json")
                self.assertTrue(any(x["facts"].get("metric")=="rms_linear" for x in brief["cards"]))
                self.assertTrue(any(x["facts"].get("state")=="YIN_ENERGY_GATED_CANDIDATE_NOT_VOICING" for x in brief["cards"]))
                self.assertTrue(any(x["facts"].get("kind")=="VOCAL_REFERENCE" for x in brief["cards"]))
                activity=sap.read_json(result/"evidence/stem-activity.json")
                self.assertEqual(set(activity["tracks"]),sap.TRACKS)
                self.assertTrue(any(x["artifact_id"]=="stem-activity" for x in brief["cards"]))
                harmony=sap.read_json(result/"evidence/accompaniment-harmony.json")
                self.assertEqual(harmony["summary"]["window_count"],2)
                self.assertEqual(sum(harmony["summary"]["relation_frames"].values()),N)
                self.assertTrue(any(x["artifact_id"]=="accompaniment-harmony" for x in brief["cards"]))
                runs=sap.read_json(result/"evidence/vocal-note-runs.json")
                self.assertEqual(runs["acceptedClaims"],0)
                self.assertTrue(any(x["artifact_id"]=="vocal-note-runs" for x in brief["cards"]))
                # An actual native waveform whose alignment is unqualified is
                # kept but never promoted to a timed reference. Simulate cleanup
                # of the producer work directory after both packages are sealed.
                u=projection.Builder(root/"unaligned",source,"controlled-fixture",CONTRACT,"1"*40,sap.file_sha(P(unified.__file__).parent/"SHA256SUMS"),stages)
                u.retain(stems,{"kind":"UNQUALIFIED_NATIVE_STEM_ALIGNMENT","source_sha256":h,"stems":{k:sap.file_sha(p) for k,p in stems.items()}});u.project()
                u.vocal_material();other=u.finish(root/"published")
                self.assertNotEqual(other,result)
                for k,p in stems.items():
                    self.assertEqual(sap.file_sha(other/"audio"/(k+".wav")),sap.file_sha(p))
                    p.unlink()
                self.assertEqual(sap.verify(other),other.name)
                self.assertFalse((other/"features/pitch.npz").exists())
                self.assertFalse((other/"evidence/stem-activity.json").exists())
                self.assertFalse((other/"evidence/accompaniment-harmony.json").exists())
                self.assertFalse((other/"evidence/vocal-note-runs.json").exists())
                absent=control_view.read_controls(other,sap.file_sha(other/"seal.json"),stem_window_seconds=1)["stem_activity"]
                self.assertEqual(absent["availability"],"NOT_PRESENT")
                self.assertTrue((other/"evidence/native-stem-observations.json").is_file())
                i=sap.ro(other/"manifest.sqlite")
                try:
                    self.assertEqual(i.execute("select status from component where key='stems'").fetchone()[0],"PARTIAL")
                    self.assertEqual(i.execute("select count(*) from part where kind='VOCAL_REFERENCE'").fetchone()[0],0)
                    self.assertEqual(i.execute("select status from component where key='timbre'").fetchone()[0],"NOT_RUN")
                finally:i.close()
                y,S=projection.read_interval(result,part)
                self.assertEqual(y.shape,(sr,1))
                # Simulate crash after package rename but before global index
                # update: recover two sealed packages into existing ledger DB.
                import catalog
                original=db.execute("select name,identity,payload from stage order by name").fetchall()
                recovered=catalog.reconcile(db,root/"published")
                self.assertEqual(len(recovered),2)
                self.assertTrue(all(r["status"]=="PARTIAL" for r in recovered))
                again=catalog.reconcile(db,root/"published")
                self.assertEqual(recovered,again)
                hits=catalog.lookup(db,"VOCAL_REFERENCE")
                self.assertTrue(hits and all(h["build_id"]==result.name for h in hits))
                hit=hits[0];p=catalog.resolve(db,hit["content_sha256"],hit["build_id"],hit["part_id"])
                y,S=projection.read_interval(p,hit["part_id"])
                self.assertEqual(y.shape,(sr,1))
                self.assertEqual(original,db.execute("select name,identity,payload from stage order by name").fetchall())
                # Corruption detected at actual consumer lookup, not reindexed.
                (result/"manifest.md").write_text("tampered")
                with self.assertRaises(ValueError):catalog.resolve(db,hit["content_sha256"],hit["build_id"],hit["part_id"])
                self.assertEqual(links["context_identity"],None)
                self.assertNotIn("INDEPENDENTLY_VERIFIED",(result/"manifest.md").read_text())
                # Native ledger is authoritative; do not trust rewritten payloads.
                with db:db.execute("update stage set payload='{}' where name='acoustic'")
                with self.assertRaises(ValueError):stages.snapshot()
            finally:db.close()
if __name__=="__main__":unittest.main()
