import unittest
import v02_b0_clock as c
class TestClock(unittest.TestCase):
    def test_geometry_budgets(self):
        a=c.clock_budget(44100*360,44100,2)
        self.assertEqual(a["raw_pcm_bytes"],127008000)
        self.assertEqual(a["prepare_output_bytes"],130*1024**2)
        self.assertEqual(a["mix_output_bytes"],77*1024**2)
        self.assertEqual(c.clock_budget(44100*60,44100,1)["raw_pcm_bytes"],10584000)
        with self.assertRaises(ValueError):c.clock_budget(48000*360,48000,2)
    def test_short_clock_refused(self):
        with self.assertRaises(ValueError):c.clock_budget(44100*19,44100,2)
    def test_partition(self):
        rows=[];groups=[]
        for n in range(110):
            h=f"{n+1:064x}";rows.append(dict(source_sha256=h,disposition="CANDIDATE_NOT_SELECTED",metadata=dict(tags=dict(title=str(n),artist="a"))))
            groups.append(dict(group_id=h,state="UNVERIFIED_WORK_GROUP",members=[dict(source_sha256=h,exact_exposure=False)]))
        z=dict(rows=rows,counts=dict(distinct_new_content_candidates=110));g=dict(groups=groups,development_provisional=[x["source_sha256"] for x in rows[:60]])
        p=c.prepare(z,g);self.assertEqual(len(p["group_ids"]),100);self.assertEqual(p["cohort"],"NOT_FROZEN")
        self.assertEqual(p,c.prepare(z,dict(g,groups=list(reversed(groups)))))
        with self.assertRaises(ValueError):c.prepare(z,dict(g,development_provisional=g["development_provisional"][:-1]+g["development_provisional"][:1]))
if __name__=="__main__":unittest.main()
