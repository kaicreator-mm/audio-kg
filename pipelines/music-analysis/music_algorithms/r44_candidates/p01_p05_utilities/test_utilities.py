import unittest
import numpy as np
from utilities import pitch_track,onset_flux,downward_expand,stereo_width,multisine_gap,_flux_frames
SR=48000
def tone(hz=220,n=48000,amp=.3):return (amp*np.sin(2*np.pi*hz*np.arange(n)/SR)).astype(np.float32)
def rms(x):return float(np.sqrt(np.mean(x.astype(float)**2)))
class UtilityTests(unittest.TestCase):
    def test_pitch(self):
        x=np.r_[tone(180,24000),tone(330,24000)];r=pitch_track(x);self.assertTrue(np.array_equal(x,r.audio));rows=r.detail['frames'];self.assertLess(abs(np.median([v['hz'] for v in rows if 3000<v['frame']<20000])-180),.5);self.assertLess(abs(np.median([v['hz'] for v in rows if 28000<v['frame']<45000])-330),.5)
    def test_pitch_noise_silence(self):
        for x in [np.zeros(48000,np.float32),np.random.default_rng(8).normal(0,.1,48000).astype(np.float32)]:self.assertTrue(all(v['hz'] is None for v in pitch_track(x).detail['frames']))
    def test_pitch_octave_ambiguity(self):
        r=pitch_track(tone(440));self.assertLess(abs(np.median([v['hz'] for v in r.detail['frames']])-440),.5)
    def test_onset(self):
        x=np.zeros(48000,np.float32);x[12000:16000]=tone(1300,4000);x[32000:36000]=tone(1900,4000);r=onset_flux(x);self.assertTrue(np.array_equal(x,r.audio));self.assertTrue(all(min(abs(a-b) for a in r.detail['frames'])<768 for b in [12000,32000]))
    def test_onset_offset_negative(self):
        x=np.zeros(48000,np.float32);x[12000:16000]=tone(1300,4000);self.assertTrue(any(abs(v-16000)<768 for v in onset_flux(x).detail['frames']))
    def test_composition(self):
        # Mask belongs to fixture, not detector output; explicit frequency truth.
        x=tone(440)+tone(730,amp=.1);z=x.copy();z[12000:12300]=0
        r=multisine_gap(z,(12000,12300),[440,730]);self.assertEqual(r.status,'RENDERED')
        s=downward_expand(r.audio,threshold_db=-30);self.assertEqual(s.status,'RENDERED');self.assertEqual(s.audio.shape,x.shape);self.assertTrue(np.array_equal(z[:12000],x[:12000]));self.assertLess(rms(s.audio-x),.003)
    def test_onset_silence(self):self.assertEqual(onset_flux(np.zeros(48000,np.float32)).detail['frames'],[])
    def test_expand(self):
        x=np.r_[tone(500,48000,.01),tone(500,48000,.4)];r=downward_expand(x);self.assertEqual(r.status,'RENDERED');self.assertAlmostEqual(20*np.log10(rms(r.audio[24000:48000])/rms(x[24000:48000])),20*np.log10(rms(x[24000:48000]))+30,delta=.1);self.assertGreater(rms(r.audio[72000:]),.99*rms(x[72000:]));self.assertTrue(np.all(np.abs(r.audio)<=np.abs(x)))
    def test_expand_identity(self):
        x=tone();self.assertTrue(np.array_equal(x,downward_expand(x,ratio=1).audio))
    def test_expand_quiet_wanted(self):
        x=tone(500,48000,.01);self.assertAlmostEqual(20*np.log10(rms(downward_expand(x).audio[24000:])/rms(x[24000:])),-13.0103,delta=.1)
    def test_width(self):
        m=tone(440,48000,.3);s=tone(730,48000,.1);x=np.column_stack([m+s,m-s]);r=stereo_width(x,1.5);self.assertEqual(r.status,'RENDERED');self.assertLess(np.max(np.abs(r.audio.mean(axis=1)-m)),5e-8);self.assertAlmostEqual(rms((r.audio[:,0]-r.audio[:,1])*.5)/rms(s),1.5,places=5)
    def test_width_mono_and_range(self):
        x=np.column_stack([tone(440,48000,.9),-tone(440,48000,.9)]);self.assertEqual(stereo_width(x,2).status,'ABSTAIN');self.assertTrue(np.array_equal(stereo_width(x,2).audio,x));self.assertFalse(np.any(stereo_width(x,0).audio))
    def test_gap(self):
        x=tone(440)+tone(730,amp=.1);z=x.copy();z[12000:12300]=0;r=multisine_gap(z,(12000,12300),[440,730]);self.assertEqual(r.status,'RENDERED');self.assertLess(np.max(np.abs(r.audio-x)),1e-7);self.assertTrue(np.array_equal(z[:12000],r.audio[:12000]));self.assertTrue(np.array_equal(z[12300:],r.audio[12300:]))
    def test_gap_wrong_reference(self):
        x=tone(440);r=multisine_gap(x,(12000,12300),[550]);self.assertEqual(r.status,'ABSTAIN');self.assertTrue(np.array_equal(x,r.audio))
    def test_gap_hidden_change(self):
        x=tone(440);clean=x.copy();clean[12000:12300]+=tone(800,300,.2);z=clean.copy();z[12000:12300]=0;r=multisine_gap(z,(12000,12300),[440]);self.assertEqual(r.status,'RENDERED');self.assertGreater(rms((r.audio-clean)[12000:12300]),.1)
    def test_invalid(self):
        x=tone();
        with self.assertRaises(ValueError):stereo_width(x)
        with self.assertRaises(ValueError):multisine_gap(x,(0,10),[440])
        with self.assertRaises(ValueError):downward_expand(x,ratio=0)
if __name__=='__main__':unittest.main()
