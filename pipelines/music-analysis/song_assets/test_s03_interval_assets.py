"""S03 bounded local waveform/geometry controls."""
import pathlib,tempfile,unittest,json,io
import numpy as np
import soundfile as sf
import sap_v2_contract as c
import s03_interval_assets as s
import sap_v2
from source_clock import NativeClock
class Interval(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.src=pathlib.Path(cls.tmp.name)/"source.wav"
        R=16000;t=np.arange(R,dtype=np.float32)/R
        sf.write(cls.src,np.column_stack((.2*np.sin(2*np.pi*440*t),.1*np.cos(2*np.pi*220*t))),R,subtype="FLOAT")
        cls.h=c.file_sha(cls.src);cls.native=NativeClock(cls.src,cls.h,keep_pcm=True)
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def setUp(self):
        self.clock=dict(sample_rate_hz=16000,frame_count=16000,source_channels=2)
        self.row=dict(id="clip",start_frame=123,end_frame=456,track="mix",source_artifact_ids=["source-master"],
            recipe=dict(operation="SLICE",recipe_sha256=s.RECIPE_SHA),quality=dict(status="UNASSESSED"))
        self.bundle=dict(format="audio-kg-s03-virtual-intervals/1",source_sha256=self.h,clock=self.clock,intervals=[self.row],acceptedClaims=0)
    def render(self,authorize=lambda *a:True):
        raw=c.canonical(self.bundle);return s.render(raw,s.sha(raw),"clip",self.src,self.native,authorize=authorize)
    def test_exact_decoded_slice(self):
        wav,r=self.render();x,rate=sf.read(io.BytesIO(wav),always_2d=True,dtype="float32")
        self.assertEqual(rate,16000);self.assertEqual(x.shape,(333,2))
        np.testing.assert_array_equal(x,self.native.pcm[123:456]);self.assertEqual(r["frames"],333)
    def test_end_boundary(self):
        self.row.update(start_frame=15999,end_frame=16000)
        self.assertEqual(self.render()[1]["frames"],1)
        self.row["end_frame"]=16001
        with self.assertRaises(ValueError):self.render()
    def test_no_unqualified_stem(self):
        self.row.update(track="vocals",source_artifact_ids=["stem-vocals"])
        with self.assertRaisesRegex(ValueError,"render scope"):self.render()
    def test_authority_and_source(self):
        with self.assertRaisesRegex(ValueError,"render authority"):self.render(lambda *a:False)
        self.bundle["source_sha256"]="0"*64
        with self.assertRaisesRegex(ValueError,"source clock"):self.render()
    def test_geometry_point_and_overlap(self):
        a=dict(build_id="1"*64)
        ep=lambda i,lo,hi:sap_v2._endpoint(a,"2"*64,i,"beat",lo,hi,"CANDIDATE")
        seg=ep("interval",100,200)
        self.assertEqual(sap_v2._relation(seg,ep("start",100,None))["predicate"],"contains")
        self.assertIsNone(sap_v2._relation(seg,ep("end",200,None)))
        x=sap_v2._relation(seg,ep("overlap",150,250))
        self.assertEqual((x["predicate"],x["start_frame"],x["end_frame"]),("overlaps",150,200))
        self.assertEqual(x["scope"],"TEMPORAL_ONLY_NOT_MUSICAL_ALIGNMENT")
if __name__=="__main__":unittest.main()
