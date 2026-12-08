import unittest, tempfile, pathlib
import v02_exposure_control as e
import v02_reference_protocol as r
import v02_local_intake as i
def row(h,t,artist="a"):
 return dict(source_sha256=h,metadata=dict(tags=dict(title=t,artist=artist)),geometry="HISTORICAL_SUPPORTED_METADATA",disposition="CANDIDATE_NOT_SELECTED")
def fixture(rows):return dict(rows=rows,counts=dict(distinct_new_content_candidates=len(rows)))
class Exposure(unittest.TestCase):
 def test_group_conflicts_and_no_clearance(self):
  z=fixture([row("a"*64,"old"),row("b"*64,"OLD"),row("c"*64,"new"),row("d"*64,"NEW"),row("e"*64,""),row("f"*64,"solo")])
  h=[row("a"*64,"old"),dict(source_sha256="9"*64,metadata=None)]
  out=e.report(z,h)
  self.assertEqual(out["historical_missing_metadata"],1)
  self.assertEqual(out["counts"],{"EXACT_HISTORICAL_EXCLUDE":1,"HISTORICAL_COLLISION_DEV_OR_EXCLUDE":1,"WITHIN_POOL_COLLISION_DEV_OR_EXCLUDE":2,"METADATA_MISSING_DEV_OR_EXCLUDE":1,"WORK_RELATION_UNVERIFIED":1})
  self.assertEqual(out["holdout_cleared"],0)
  self.assertTrue(all(x["holdout"]=="NOT_CLEARED" for x in out["rows"]))
  with self.assertRaises(ValueError):e.report(z,h,history_complete=True)
 def test_duplicate_candidate_fails(self):
  z=fixture([row("a"*64,"x"),row("a"*64,"y")])
  with self.assertRaises(ValueError):e.source_rows(z)
 def test_pinned_receipt_drift(self):
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d)/"r";h=i.write_private(p,{"a":1})
   self.assertEqual(e.load_pinned(p,h),{"a":1})
   p.write_text("{}")
   with self.assertRaises(ValueError):e.load_pinned(p,h)
class Reference(unittest.TestCase):
 def test_separate_denominators(self):
  common=dict(split="locked_final",groups=6,independent=True,frozen=True,paired=True)
  self.assertEqual(r.evidence_status("chord",evaluated_seconds=239,**common),"NOT_ASSESSED")
  self.assertEqual(r.evidence_status("beat",reference_events=119,**common),"NOT_ASSESSED")
  self.assertTrue(r.evidence_status("chord",evaluated_seconds=240,**common).startswith("SUFFICIENT"))
  self.assertTrue(r.evidence_status("beat",reference_events=120,**common).startswith("SUFFICIENT"))
 def test_no_qualification_from_model_or_unfrozen(self):
  for flag in ("independent","frozen","paired"):
   a=dict(split="iteration",groups=8,evaluated_seconds=480,reference_events=500,independent=True,frozen=True,paired=True);a[flag]=False
   self.assertEqual(r.evidence_status("chord",**a),"NOT_ASSESSED")
  with self.assertRaises(ValueError):r.evidence_status("beat",split="locked_final",groups=9,reference_events=1000)
 def test_protocol_fixed(self):
  self.assertEqual(sum(r.cards()["planned_sources"].values()),28)
  self.assertEqual(r.cards()["final_claim"],"NOT_ASSESSED")
  self.assertEqual(r.cards()["metrics"]["beat"]["tolerance_seconds"],.07)
if __name__=="__main__":unittest.main()
