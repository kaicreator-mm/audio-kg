import unittest
from lyric_segments import plan,stitch,diagnostics,concat,key
class T(unittest.TestCase):
    def test_plan_exact_and_tail(self):
        self.assertEqual(plan(20),[(0.0,10.0),(5.0,15.0),(10.0,20.0)])
        self.assertEqual(plan(20,window=20,hop=10),[(0.0,20.0)])
        self.assertEqual(plan(21,window=10,hop=5,min_tail=2),[(0.0,10.0),(5.0,15.0),(10.0,20.0),(15.0,21.0)])   # 6 s tail is a full window
        self.assertEqual(plan(11.5,window=10,hop=5,min_tail=2),[(0.0,10.0),(5.0,11.5)])
        self.assertEqual(plan(10,window=10,hop=5,min_tail=2),[(0.0,10.0)])
        for bad in ((5,10,5),(20,0,5),(20,10,15)):
            with self.assertRaises(ValueError):plan(*bad)
    def test_overlap_duplicate_removed_unique_kept(self):
        w1=[{'start':0.5,'end':3.0,'text':'abc'},{'start':6.0,'end':9.0,'text':'def'}]
        w2=[{'start':6.2,'end':9.1,'text':'def'},{'start':12.0,'end':15.0,'text':'ghi'}]   # def heard in both windows
        r=stitch(w1+w2,20)
        self.assertEqual(r['text'],'abc def ghi');self.assertEqual(r['removed_overlap_duplicates'],1);self.assertEqual(r['kept_segments'],3)
    def test_same_text_different_time_is_kept(self):
        r=stitch([{'start':1,'end':2,'text':'refrain'},{'start':15,'end':16,'text':'refrain'}],20)
        self.assertEqual(r['text'],'refrain refrain');self.assertEqual(r['removed_overlap_duplicates'],0)
    def test_hallucination_repetition_is_reported_not_hidden(self):
        segs=[{'start':i*2.0,'end':i*2.0+2.0,'text':'မြန်မာ'} for i in range(10)]
        r=stitch(segs,20);d=diagnostics(r)
        self.assertEqual(r['kept_segments'],10);self.assertEqual(d['repeated_segments'],9);self.assertEqual(d['nonempty_segments'],10)
    def test_empty_is_empty_not_no_singing(self):
        r=stitch([],20);self.assertEqual(r['text'],'');self.assertEqual(r['time_coverage_s'],0);self.assertIs(r['no_singing_inferred'],False)
        r=stitch([{'start':0,'end':5,'text':'... !! '}],20)   # punctuation/symbol only: kept verbatim, no text, no coverage
        self.assertEqual(r['text'],'');self.assertEqual(r['segments'][0]['text'],'... !! ');self.assertEqual(r['eligible_segments'],0)
        r=stitch([{'start':0,'end':5,'text':'်'}],20)   # Myanmar signs are Unicode marks: eligible by the #215 rule (segment-level proxy only)
        self.assertEqual(r['eligible_segments'],1)
    def test_coverage_union_counts_overlap_once(self):
        r=stitch([{'start':0,'end':6,'text':'a'},{'start':4,'end':10,'text':'b'}],20);self.assertEqual(r['time_coverage_s'],10)
    def test_determinism(self):
        segs=[{'start':0,'end':1,'text':'a'},{'start':1,'end':2,'text':'b'},{'start':1.1,'end':2.1,'text':'b'},{'start':2,'end':3,'text':'c'},{'start':3,'end':4,'text':'d'}]
        import json,copy
        self.assertEqual(json.dumps(stitch(segs,10),sort_keys=True),json.dumps(stitch(copy.deepcopy(segs),10),sort_keys=True))
        with self.assertRaises(ValueError):stitch(list(reversed(segs)),10)   # unordered input rejected, never silently resorted
    def test_rejects_invalid(self):
        for bad in ([{'start':2,'end':1,'text':'a'}],[{'start':5,'end':6,'text':'a'},{'start':1,'end':2,'text':'b'}],[{'start':0,'end':25,'text':'a'}],[{'start':0,'end':1}]):
            with self.assertRaises(ValueError):stitch(bad,20)
        self.assertEqual(key('a. ဘာ'), 'aဘာ');self.assertEqual(key('၁၂။'),'')
    def test_concat_parts(self):
        self.assertEqual(concat([[{'start':0,'end':2,'text':'x'}],[{'start':2,'end':4,'text':'y'}]],10)['text'],'x y')
    def test_concat_cross_part_overlap(self):
        a=[{'start':0,'end':3,'text':'a'}];b=[{'start':2,'end':4,'text':'b'}]
        with self.assertRaises(ValueError):concat([a,b],20)
        self.assertEqual(stitch(a+b,20)['status'],'STITCHED_CANDIDATE')
if __name__=='__main__':unittest.main()
