import unittest
import s03_feature_references as f
class Feature(unittest.TestCase):
    def setUp(self):
        self.clock=dict(sample_rate_hz=100,frame_count=1000,source_channels=1)
    def beats(self,p):
        return [dict(id=str(i),kind="beat",track="mix",state="CANDIDATE",start_frame=x,end_frame=None) for i,x in enumerate(p)]
    def test_four_gaps(self):
        rows,n=f.beat_spans(self.beats([0,50,100,150,200,250,300,350,400]),self.clock)
        self.assertEqual([(r["start_frame"],r["end_frame"]) for r in rows],[(0,200),(200,400)])
        self.assertEqual(n,0);self.assertEqual(len(rows[0]["record_ids"]),5)
    def test_irregular_and_duplicate(self):
        for p in ([0,50,100,101,200],[0,50,50,150,200]):
            self.assertEqual(f.beat_spans(self.beats(p),self.clock),([],1))
    def test_no_meter_or_missing_point(self):
        self.assertEqual(f.beat_spans(self.beats([0,50,100,150]),self.clock),([],0))
        self.assertIn("NOT_METER",f.RHYTHM_RECIPE["scope"])
    def test_explicit_repeat_only(self):
        row=lambda id,a,b,g:dict(id=id,start_frame=a,end_frame=b,value=dict(repeat_group=g))
        a=row("a",0,100,None);b=row("b",100,200,None)
        self.assertEqual(f.structure_candidates([a,b]),[])
        a["value"]["repeat_group"]=b["value"]["repeat_group"]="g"
        self.assertEqual(f.structure_candidates([a,b])[0]["state"],"CANDIDATE")
        b["start_frame"]=99
        self.assertEqual(f.structure_candidates([a,b]),[])
if __name__=="__main__":unittest.main()
