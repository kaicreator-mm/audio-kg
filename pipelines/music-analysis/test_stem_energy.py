import json
import math
from pathlib import Path
import unittest
from music_algorithms.stem_energy import measure,ROLES
from music_algorithms.structure import boundary_candidates

def rows(xs,rate=10,start=100,tail=None):
    out=[]
    for i,x in enumerate(xs):
        n=tail if tail is not None and i==len(xs)-1 else rate
        out.append(dict(start_frame=start+i*rate,end_frame=start+i*rate+n,
                        sample_values=2*n,rms=x))
    return out

class Tests(unittest.TestCase):
    def test_weighted_rms_and_tail(self):
        q=rows([.1,.3],tail=5)
        z=measure({k:q for k in ROLES},10,100,115)
        self.assertAlmostEqual(z["tracks"]["bass"]["interval_rms"],math.sqrt((.01*10+.09*5)/15))
        self.assertEqual(z["tracks"]["bass"]["four_second"][0]["end_frame"],115)
        self.assertEqual(z["boundary_candidates"],[])
    def test_exact_change_and_multitrack(self):
        q=rows([.01]*4+[.1]*4)
        z=measure({k:q for k in ROLES},10,100,180)
        self.assertEqual(len(z["boundary_candidates"]),1)
        b=z["boundary_candidates"][0]
        self.assertEqual((b["boundary_frame"],b["track_count"]),(140,4))
        self.assertAlmostEqual(b["score"],72)
        self.assertAlmostEqual(z["tracks"]["vocals"]["selected_changes"][0]["delta_db"],20)
    def test_single_track_change_not_boundary(self):
        z=measure({k:rows([.01]*4+[.1]*4 if k=="bass" else [.05]*8) for k in ROLES},10,100,180)
        self.assertEqual(z["boundary_candidates"],[])
        self.assertTrue(z["tracks"]["bass"]["selected_changes"])
    def test_silence_and_small_signal(self):
        for v in [0.,1e-8,.1]:
            z=measure({k:rows([v]*8) for k in ROLES},10,100,180)
            self.assertEqual(z["boundary_candidates"],[])
            self.assertTrue(all(not t["selected_changes"] for t in z["tracks"].values()))
    def test_bad_geometry(self):
        for field,value in [("start_frame",101),("sample_values",3),("rms",-1),("rms",float("nan"))]:
            q=rows([.1]*8);q[0][field]=value
            with self.assertRaises(ValueError):measure({k:q for k in ROLES},10,100,180)
    def test_existing_structure_rank(self):
        def z(role,db):return dict(track=role,delta_db=db,direction="RISE")
        out=boundary_candidates({20:[z("bass",25),z("other",25)],30:[z("bass",10),z("other",10),z("vocals",10)],80:[z("bass",10),z("other",10)]},10)
        self.assertEqual([b["boundary_frame"] for b in out],[30,80])
        self.assertEqual(out[0]["track_count"],3)
    def test_real_archived_observations(self):
        archive=json.loads((Path(__file__).resolve().parents[2] / "docs/architecture/v020/sap-v2/P05-FIRST-ADAPTATION-RESULT.json").read_text(encoding="utf8"))
        for row in archive["rows"]:
            x=json.loads(row["raw"]);start,end=x["interval"];rate=x["clock"]["sample_rate_hz"]
            tracks={}
            for role,t in x["activity"].items():
                # Equal channel count across the retained native intervals; RMS aggregation is channel-count invariant.
                tracks[role]=[dict(start_frame=a,end_frame=b,sample_values=b-a,rms=v)
                              for a,b,v in zip(t["start_frame"],t["end_frame"],t["rms_linear"])]
            z=measure(tracks,rate,start,end)
            self.assertEqual(z["acceptedClaims"],0)
            for role,t in z["tracks"].items():
                self.assertEqual(len(t["one_second"]),8)
                self.assertEqual(len(t["four_second"]),2)
                self.assertAlmostEqual(t["interval_rms"],math.sqrt(sum(v*v for v in x["activity"][role]["rms_linear"])/8))
            for b in z["boundary_candidates"]:
                self.assertGreaterEqual(b["start_frame"],start)
                self.assertLessEqual(b["end_frame"],end)
            print("RETAINED",row["alias"],"boundaries",len(z["boundary_candidates"]),"changes",sum(len(v["selected_changes"]) for v in z["tracks"].values()),flush=True)
if __name__=="__main__": unittest.main(verbosity=2)
