import unittest,copy
from v02_r31_timbre_consume import select,extend
from v02_r3_vocal_sidecar import canonical,sha
class ConsumeTests(unittest.TestCase):
    def fixture(self):
        src="a"*64;roles=[];rs=[]
        for role in ("estimated_vocals","estimated_residual"):
            roles.append(dict(role=role,role_sha256="b"*64,pcm_sha256="c"*64))
            gs=[];cs=[]
            for i in range(10):
                lo=i*12288;hi=lo+12288;gs.append(dict(relative_start=lo,relative_end_exclusive=hi,state="UNKNOWN_PITCH_OR_SUPPORT",diagnostic=None,pitches_hz=[None]*6))
                cs.append(dict(relative_start=lo,relative_end_exclusive=hi,harmonic_state="UNKNOWN_PITCH_OR_SUPPORT",frames=[dict(cepstral_support=[lo+j*2048,lo+(j+1)*2048],resonance_support=[lo+j*2048+512,lo+j*2048+1536],pitch_hz=None,cepstral=dict(grid_hz=list(range(250,4001,250)),log_envelope=list(range(16)),envelope_rms=1.,residual_rms=2.),resonance=dict(state="DESCRIPTIVE_ONLY",high_band_share=.2)) for j in range(6)]))
            rs.append(dict(role=role,role_sha256="b"*64,pcm_sha256="c"*64,native_clip_frames=[0,352800],native_rate=44100,analysis=dict(relative_rate=16000,samples=128000,group_samples=12288,tail_samples=5120,groups=gs,complementary=dict(groups=cs,tail_samples=5120))))
        a=dict(source_sha256=src,clip_id="x",native_support=dict(native_start=0,native_end_exclusive=352800,native_rate=44100),roles=roles,inventory_sha256=sha(canonical({})))
        h=sha(canonical(a));return dict(anchor=a,request_sha256=h,cards={},prompt=h),dict(clip=dict(id="x",source_sha256=src,native_frames=[0,352800]),envelope_reference=rs)
    def test_select(self):
        s,i=self.fixture();c,n=select(s,i,"d"*64);self.assertEqual(len(c),840);self.assertEqual(n["estimated_vocals"]["selected_frames"],60)
    def test_skip_known(self):
        s,i=self.fixture();i["envelope_reference"][0]["analysis"]["groups"][0]["diagnostic"]={};c,n=select(s,i,"d"*64);self.assertEqual(len(c),798)
    def test_role_pin(self):
        s,i=self.fixture();i["envelope_reference"][0]["pcm_sha256"]="e"*64
        with self.assertRaises(ValueError):select(s,i,"d"*64)
    def test_support(self):
        s,i=self.fixture();i["envelope_reference"][0]["analysis"]["complementary"]["groups"][0]["frames"][0]["cepstral_support"][1]+=1
        with self.assertRaises(ValueError):select(s,i,"d"*64)
    def test_extend(self):
        s,i=self.fixture();a,n=extend(s,i,"d"*64,"e"*64);self.assertEqual(a["anchor"]["inventory_sha256"],sha(canonical(a["cards"])));self.assertEqual(a["anchor"]["timbre_complement"]["original_sidecar_sha256"],sha(canonical(s)))
