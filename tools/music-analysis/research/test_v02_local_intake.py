import pathlib,tempfile,unittest
import v02_local_intake as v
P=pathlib.Path
def row(h,title,rate=44100,duration=200):
    return dict(source_sha256=h,metadata=dict(rate=rate,channels=2,duration_metadata_seconds=duration,tags={"title":title}),status="READ_OK")
class TestIntake(unittest.TestCase):
    def test_title_normalization(self):
        self.assertEqual(v.norm("Ａ B-Ｃ"),"abc")
        self.assertEqual(v.norm("မြန်မာ"),"မြန်မာ")
        self.assertEqual(v.title_hint({}),"")
    def test_duplicate_and_history_collision(self):
        old=next(iter(v.OLD));h="a"*64
        rows=[row(old,"song"),row(h,"S O N G",48000),row(h,"song"),row("b"*64,"other",duration=400),{"status":"INTAKE_FAILED"}]
        z=v.classify(rows,[row(old,"song")])
        self.assertEqual(z["distinct_new_content_candidates"],2)
        self.assertEqual(z["EXACT_DUPLICATE_OR_OLD"],2)
        self.assertEqual(z["COMPATIBILITY_PREFLIGHT_REQUIRED"],2)
        self.assertEqual(rows[1]["group_status"],"HISTORICAL_TITLE_COLLISION_DEV_OR_EXCLUDE")
        self.assertEqual(rows[3]["group_status"],"CANDIDATE_GROUP_UNVERIFIED")
        self.assertEqual(z["INTAKE_FAILED"],1)
    def test_candidate_not_holdout_clearance(self):
        rows=[row("c"*64,"new"),row("d"*64,"NEW"),row("e"*64,"")]
        z=v.classify(rows,[])
        self.assertEqual(z["within_pool_title_collision_groups"],1)
        self.assertEqual(z["CANDIDATE_GROUP_UNVERIFIED"],3)
        self.assertTrue(all(x["disposition"]=="CANDIDATE_NOT_SELECTED" for x in rows))
    def test_scan_order_excludes_links(self):
        with tempfile.TemporaryDirectory() as d:
            p=P(d);(p/"a.mp3").write_bytes(b"a");(p/"b.flac").write_bytes(b"b");(p/"ignored.txt").write_text("x");(p/"link.mp3").symlink_to(p/"a.mp3")
            self.assertEqual(v.scan(p,100),v.scan(p,100))
            rows,count,_=v.scan(p,100)
            self.assertEqual(count,2);self.assertEqual({r for _,r in rows},{"a.mp3","b.flac"})
            with self.assertRaises(ValueError):v.scan(p,401)
    def test_exclusive_private_file(self):
        with tempfile.TemporaryDirectory() as d:
            p=P(d)/"out";pin=v.write_private(p,{"x":1})
            self.assertEqual(v.file_sha(p),pin);self.assertEqual(p.stat().st_mode&0o777,0o600)
            with self.assertRaises(FileExistsError):v.write_private(p,{"x":2})
    def test_failed_probe_is_not_valid_source(self):
        with tempfile.TemporaryDirectory() as d:
            p=P(d)/"broken.mp3";p.write_bytes(b"not audio")
            self.assertEqual(v.identity(p,"opaque")["status"],"INTAKE_FAILED")
if __name__=="__main__":unittest.main()
