import unittest
import v02_exposure_control as g
def row(h,title,path,geometry="HISTORICAL_SUPPORTED_METADATA"):
    return dict(status="READ_OK",disposition="CANDIDATE_NOT_SELECTED",source_sha256=h*64,path=path,geometry=geometry,metadata=dict(tags=dict(title=title)))
class TestExposure(unittest.TestCase):
    def test_null_historical_metadata(self):
        self.assertEqual(g.hints(dict(metadata=None)),set())
        self.assertEqual(g.hints(dict(metadata=None,path='Track.mp3')) , {'track'})
    def test_transitive_collision_and_exact_exclusion(self):
        rows=[row("a","X","a.mp3"),row("b","X","Y.mp3"),row("c","Y","z.mp3"),row("d","Other","other.mp3")]
        groups,c=g.cluster(dict(rows=rows),{"a"*64:{"x"}})
        self.assertEqual(len(groups),2)
        self.assertEqual(c["EXCLUDE_EXACT_HISTORICAL"],1)
        self.assertEqual(c["DEV_ONLY_PENDING_WORK_GROUP_CLEARANCE"],3)
        self.assertEqual(c["multi_member_hint_groups"],1)
        self.assertEqual(c["EXPOSURE_LINK_OR_HINT"],1)
    def test_missing_metadata_never_clearance(self):
        groups,c=g.cluster(dict(rows=[row("a","","opaque.mp3")]),{})
        self.assertEqual(groups[0]["state"],"UNVERIFIED_WORK_GROUP")
        self.assertEqual(groups[0]["members"][0]["disposition"],"DEV_ONLY_PENDING_WORK_GROUP_CLEARANCE")
    def test_unique_group_dev_and_compat(self):
        rows=[row("a","Song","a.mp3"),row("b","Song","b.mp3"),row("c","Other","c.mp3","COMPATIBILITY_PREFLIGHT_REQUIRED"),row("d","Third","d.mp3")]
        groups,_=g.cluster(dict(rows=rows),{})
        selected=g.dev_candidate(groups,3)
        self.assertEqual(len({x["group_id"] for x in selected}),3)
        self.assertEqual(sum(x["geometry"]=="COMPATIBILITY_PREFLIGHT_REQUIRED" for x in selected),1)
        self.assertEqual(selected,g.dev_candidate(list(reversed(groups)),3))
    def test_fail_on_duplicate_bytes(self):
        rows=[row("a","One","a.mp3"),row("a","Two","b.mp3")]
        with self.assertRaises(ValueError):g.cluster(dict(rows=rows),{})
    def test_shortfall_is_not_replacement(self):
        groups,_=g.cluster(dict(rows=[row("a","One","a.mp3")]),{"a"*64:{"one"}})
        with self.assertRaises(ValueError):g.dev_candidate(groups,1)
if __name__=="__main__":unittest.main()
