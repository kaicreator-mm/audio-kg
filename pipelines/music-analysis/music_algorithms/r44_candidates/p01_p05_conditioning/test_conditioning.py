import unittest
import numpy as np
from conditioning import *
N=48000;t=np.arange(N)/SR

def tone(f,a=.2): return (a*np.sin(2*np.pi*f*t)).astype(np.float32)
def noise(seed=3): return np.random.default_rng(seed).normal(0,.08,N).astype(np.float32)
class Tests(unittest.TestCase):
    def test_missing_f0(self):
        for f in (110,220,330):
            x=tone(2*f)+tone(3*f,.1); r=harmonic_sieve(x,[f/1 if f>=80 else 80,2*f] if 2*f<=600 else [f, f/2]); self.assertEqual(r.status,'OBSERVED'); self.assertEqual(r.detail['f0_hz'],f); np.testing.assert_array_equal(x,r.audio)
    def test_pure_tone_refusal(self): self.assertEqual(harmonic_sieve(tone(220),[110,220,440]).status,'ABSTAIN')
    def test_even_only_ambiguity(self):
        r=harmonic_sieve(tone(440)+tone(880,.1),[220,440]); self.assertEqual(r.detail['f0_hz'],440) # observed waveform ambiguity, not nominal generator F0
    def test_lags(self):
        ref=noise()
        for lag in (-120,-17,17,120):
            x=np.zeros_like(ref)
            if lag>0:x[lag:]=ref[:-lag]
            else:x[:lag]=ref[-lag:]
            r=gcc_align(x,ref); self.assertEqual(r.detail['lag'],lag); self.assertEqual(r.status,'RENDERED'); np.testing.assert_array_equal(r.audio[120:-120],ref[120:-120])
    def test_periodic_refusal(self): self.assertEqual(gcc_align(tone(400),tone(400),max_delay=600).status,'ABSTAIN')
    def test_low_energy(self): self.assertEqual(gcc_align(np.zeros(N,np.float32),noise()).status,'ABSTAIN')
    def test_gated(self):
        x=tone(500,.05); x[:24000]=0; r=gated_rms(x,-20); self.assertAlmostEqual(20*np.log10(np.sqrt(np.mean(r.audio[24000:]**2))),-20,places=5); self.assertTrue(np.all(r.audio[:24000]==0))
    def test_gate_refusal(self): self.assertEqual(gated_rms(tone(500,.0001)).status,'ABSTAIN')
    def test_peak_guard(self):
        x=tone(500,.01); x[0]=.99; r=gated_rms(x); self.assertLessEqual(np.max(np.abs(r.audio)),1.0)
    def test_dc(self):
        x=tone(500)+np.float32(.12); r=dc_block(x); self.assertLess(abs(np.mean(r.audio[24000:])),1e-6)
    def test_dc_constant(self): self.assertLess(np.max(np.abs(dc_block(np.full(N,.2,np.float32)).audio)),1e-8)
    def test_dc_low_frequency_harm(self):
        x=tone(2); r=dc_block(x,10); self.assertLess(np.std(r.audio[24000:]),.25*np.std(x[24000:]))
    def test_dropout(self):
        x=noise(); x[1000:1100]=0; x[2000:2200]=0; x[:100]=0; x[-100:]=0; r=dropout_runs(x); self.assertEqual(r.detail['spans'],[(1000,1100),(2000,2200)]); np.testing.assert_array_equal(x,r.audio)
    def test_intentional_silence(self):
        x=tone(500); x[1000:1100]=0; self.assertIn((1000,1100),dropout_runs(x).detail['spans'])
    def test_chain(self):
        x=noise()+np.float32(.1); r=dc_block(x); q=gated_rms(r.audio,-24); self.assertEqual(q.status,'RENDERED'); self.assertEqual(q.audio.shape,x.shape); self.assertLess(abs(np.mean(q.audio[24000:])),.003)
    def test_transition_equivalence(self):
        for seed in range(32):
            z=np.random.default_rng(seed).random(48000)<.2
            np.testing.assert_array_equal(transitions(z),np.flatnonzero(np.diff(np.r_[False,z,False].astype(np.int8))))
        for z in (np.ones(10,bool),np.zeros(10,bool)):
            np.testing.assert_array_equal(transitions(z),np.flatnonzero(np.diff(np.r_[False,z,False].astype(np.int8))))
    def test_unrelated_refusal(self): self.assertEqual(gcc_align(noise(1),noise(2)).status,"ABSTAIN")
    def test_invalid(self):
        with self.assertRaises(ValueError): dc_block(np.zeros(N))
        with self.assertRaises(ValueError): gated_rms(noise(),-40,-30)
        with self.assertRaises(ValueError): harmonic_sieve(noise(),[220,220])
if __name__=='__main__': unittest.main()
