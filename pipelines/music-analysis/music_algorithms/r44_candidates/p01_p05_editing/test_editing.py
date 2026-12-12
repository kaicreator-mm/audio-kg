import unittest
import numpy as np
from editing import octave_path,crossfade_remove,stereo_balance,soft_saturate,narrowband_notch,SR

def tone(f=440,a=.2,n=48000):return (a*np.sin(2*np.pi*f*np.arange(n)/SR)).astype(np.float32)
def level(x,f):
    z=np.asarray(x,dtype=float);return abs(np.dot(z,np.exp(-2j*np.pi*f*np.arange(len(z))/SR)))*2/len(z)

class EditingTests(unittest.TestCase):
    def test_octave(self):
        x=tone(220);h=np.tile([220.,440.],(100,1));c=np.tile([.9,.6],(100,1));c[40:42]=[.6,.9];r=octave_path(x,h,c,jump_penalty=.5);self.assertTrue(np.array_equal(r.audio,x));self.assertTrue(np.all(np.array(r.detail['hz'])==220));self.assertEqual(r.status,'OBSERVED')
    def test_octave_gap_and_true_jump(self):
        x=tone();h=np.tile([220.,440.],(100,1));c=np.tile([.9,.6],(100,1));c[10]=0;c[50:52]=[.6,.9];r=octave_path(x,h,c,jump_penalty=.5);self.assertEqual(r.detail['hz'][10],0);self.assertEqual(r.detail['hz'][50],220) # genuine short octave would be missed
    def test_octave_invalid(self):
        with self.assertRaises(ValueError):octave_path(tone(),np.zeros((1,2)),np.ones((1,2)))
    def test_crossfade(self):
        x=tone(500);a,b=12000,16824;r=crossfade_remove(x,[(a,b)],480);self.assertEqual(r.status,'RENDERED');self.assertEqual(len(r.audio),len(x)-(b-a)-480);self.assertTrue(np.array_equal(r.audio[:a-480],x[:a-480]));self.assertTrue(np.array_equal(r.audio[a:],x[b+480:]));self.assertEqual(r.detail['edits'][0]['output_overlap'],[a-480,a]);self.assertLess(np.max(np.abs(np.diff(r.audio[a-482:a+2]))),.02)
    def test_crossfade_antiphase(self):
        x=np.full(48000,.2,np.float32);x[20000:]=-.2;r=crossfade_remove(x,[(12000,20000)],480);self.assertLess(abs(r.audio[11760]),.002) # unavoidable cancellation
    def test_crossfade_bounds(self):
        with self.assertRaises(ValueError):crossfade_remove(tone(),[(12000,18000),(18200,20000)],480)
    def test_balance(self):
        x=np.stack([tone(a=.4),tone(a=.2)],axis=1);r=stereo_balance(x,max_cut_db=12,tolerance_db=0);self.assertEqual(r.status,'RENDERED');self.assertLess(abs(r.detail['output_difference_db']),1e-9);self.assertTrue(np.array_equal(r.audio[:,1],x[:,1]));self.assertTrue(np.all(np.abs(r.audio)<=np.abs(x)))
    def test_balance_refusal_and_cap(self):
        x=np.stack([tone(a=.4),tone(a=.01)],axis=1);r=stereo_balance(x,3);self.assertAlmostEqual(r.detail['cut_db'],3);x[:,1]=0;self.assertEqual(stereo_balance(x).status,'ABSTAIN')
    def test_saturation(self):
        x=tone(1000,.7);r=soft_saturate(x,12,4);self.assertEqual(r.status,'RENDERED');self.assertEqual(len(r.audio),len(x));self.assertLess(np.max(np.abs(r.audio)),.3);self.assertTrue(np.array_equal(soft_saturate(x,0).audio,x))
    def test_saturation_alias(self):
        x=tone(10000,.9);a=soft_saturate(x,12,1).audio[4800:-4800];b=soft_saturate(x,12,4).audio[4800:-4800];self.assertLess(level(b,18000),level(a,18000)*.1)
    def test_notch(self):
        x=tone(500,.3)+tone(733,.1);r=narrowband_notch(x,[500],30);self.assertEqual(r.status,'RENDERED');a=r.audio[24000:];self.assertLess(level(a,500),.001);self.assertGreater(level(a,733),.098)
    def test_notch_wrong_target(self):
        x=tone(500,.3);r=narrowband_notch(x,[500],30);self.assertLess(level(r.audio[24000:],500),.001) # genuine same-frequency content lost
    def test_notch_invalid(self):
        with self.assertRaises(ValueError):narrowband_notch(tone(),[500,502])
    def test_multiple_splices(self):
        x=tone(733);original=x.copy();r=crossfade_remove(x,[(10000,12000),(30000,33000)],240)
        self.assertEqual(len(r.audio),42520);self.assertEqual(r.detail['edits'][1]['output_overlap'],[27520,27760])
        self.assertTrue(np.array_equal(r.audio[10000:27520],x[12240:29760]));self.assertTrue(np.array_equal(x,original))
    def test_octave_state_mask(self):
        x=tone();h=np.tile([220.,440.],(100,1));c=np.tile([.9,.6],(100,1));h[30:35,0]=0;r=octave_path(x,h,c);self.assertEqual(r.detail['hz'][30:35],[440.]*5)
    def test_stereo_invalid(self):
        with self.assertRaises(ValueError):stereo_balance(tone())
    def test_composition(self):
        x=tone(500,.2)+tone(733,.1);r=narrowband_notch(x,[500],30);q=crossfade_remove(r.audio,[(12000,16824)],480);self.assertEqual(q.status,'RENDERED');self.assertEqual(len(q.audio),42696);self.assertTrue(np.array_equal(q.audio[:11520],r.audio[:11520]));self.assertLess(level(q.audio[-24000:],500),.001)
if __name__=='__main__':unittest.main()
