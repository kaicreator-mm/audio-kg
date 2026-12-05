import unittest
from vocal_runs import measure
class TestVocalRuns(unittest.TestCase):
    def test_group_gap_and_asr_overlap_union(self):
        def n(i,a,b,m):return dict(id=i,kind="note",track="vocals",state="CANDIDATE",start_frame=a,end_frame=b,value={"midi":m})
        def l(i,a,b,route,align):return dict(id=i,kind="lyric",track="vocals",state="CANDIDATE",start_frame=a,end_frame=b,provenance_id=route,value={"alignment":align,"text":"do not copy"})
        notes=[n("n1",0,400,60),n("n2",350,800,64),n("n3",1100,1500,62),n("n4",2200,2400,60)]
        lyrics=[l("a",0,600,"asr_omni","INPUT_CHUNK"),l("b",500,900,"asr_omni","INPUT_CHUNK"),l("c",1000,1500,"asr_whisper","DECODER_SEGMENT"),l("d",0,3000,"asr_unknown","NONE")]
        q=measure(notes,lyrics,3000,1000)
        self.assertEqual(q["summary"]["run_count"],1)
        self.assertEqual(q["summary"]["excluded_note_count"],1)
        r=q["runs"][0]
        self.assertEqual(r["note_candidate_frames"],1200)
        self.assertEqual(r["asr_interval_overlap"]["asr_omni"]["overlap_frames"],900)
        self.assertEqual(r["asr_interval_overlap"]["asr_whisper"]["overlap_frames"],500)
        self.assertEqual(q["summary"]["multi_route_overlap_runs"],1)
        self.assertNotIn("do not copy",str(q))
        self.assertIsNone(measure([],lyrics,3000,1000))
