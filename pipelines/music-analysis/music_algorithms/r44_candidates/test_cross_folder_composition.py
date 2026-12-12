"""Five source-free cross-folder composition fixtures, not production pipelines."""
import sys, unittest
from pathlib import Path
import numpy as np
from scipy import signal
ROOT=Path(__file__).resolve().parent
for folder in ('p01','p04_fir_eq','p04_block_truepeak','p04_relative_deess','p04_peak_compressor','p05_repair','p05_alternatives','p03_anchored_wsola','p01_p05_composition'):
    sys.path.insert(0,str(ROOT/folder))
from pitch import pitch_shift
from r44_fir_eq import render as eq, Band
from block_truepeak import render as peak_limit
from relative_deess import render as deess, Settings as DeessSettings
from r44_peak_compressor import compress, Settings as CompressSettings
from repair import denoise_reference_wiener
from alternatives import click_innovations, hermite_declick
from anchored_wsola import render as anchored
from composition import uniform_peak_cap

def tone(f,a=.2,n=96000):return (a*np.sin(2*np.pi*f*np.arange(n)/48000)).astype(np.float32)
def mse(a,b):return float(np.mean((a.astype(float)-b)**2))
def peak_grid(x):return np.max(abs(signal.resample_poly(x.astype(float),16,1,window=('kaiser',12))))
class CrossFolderTests(unittest.TestCase):
    def test_pitch_eq(self):
        x=tone(440); b=x.tobytes(); a=pitch_shift(x,100); self.assertEqual(a.status,'RENDERED'); y,r=eq(a.audio,[Band(466,1,-3)]); self.assertEqual(r['state'],'RENDERED'); self.assertEqual(y.shape,x.shape); self.assertEqual(x.tobytes(),b)
        sl=slice(9600,-9600); self.assertLess(abs(20*np.log10(np.linalg.norm(y[sl])/np.linalg.norm(a.audio[sl]))+3),.2)
        z=y[sl]; f=np.argmax(abs(np.fft.rfft(z*np.hanning(len(z)),n=262144)))*48000/262144; self.assertLess(abs(f-440*2**(100/1200)),.2)
    def test_deess_then_peak(self):
        x=tone(500,.08)+tone(6500,.35); y,r=deess(x,DeessSettings(absolute_db=-36,relative_db=-8)); self.assertEqual(r['state'],'RENDERED'); q=peak_limit(y,-12); self.assertIn(q.status,('RENDERED','IDENTITY')); self.assertEqual(q.audio.shape,x.shape); self.assertLessEqual(peak_grid(q.audio),10**(-12/20))
    def test_denoise_then_compress(self):
        x=tone(750,.4); rng=np.random.default_rng(33); noise=rng.normal(0,.05,len(x)).astype(np.float32); reference=rng.normal(0,.05,len(x)).astype(np.float32); damaged=x+noise; before=damaged.tobytes(); a=denoise_reference_wiener(damaged,reference); self.assertEqual(a.status,'RENDERED'); self.assertLess(mse(a.audio,x),mse(damaged,x)); y,r=compress(a.audio,settings=CompressSettings(threshold_db=-20,ratio=4)); self.assertEqual(y.shape,x.shape); self.assertTrue(np.all(abs(y)<=abs(a.audio))); self.assertEqual(damaged.tobytes(),before)
    def test_diagnostic_then_authorized_fixture_mask(self):
        x=tone(440,.3); damaged=x.copy(); i=12001; damaged[i]+=.5; hits=click_innovations(damaged); self.assertIn(i,hits)
        # Known generator coordinate, NOT inferred permission from detector output.
        y=hermite_declick(damaged,[(i,i+1)]); self.assertEqual(y.status,'RENDERED'); self.assertLess(mse(y.audio,x),mse(damaged,x)); np.testing.assert_array_equal(y.audio[:i],damaged[:i]); np.testing.assert_array_equal(y.audio[i+1:],damaged[i+1:])
    def test_anchor_then_scalar_peak(self):
        x=tone(220,.15,144000); x[36000]+=.7; a=anchored(x,1.1,[36000]); self.assertEqual(a.status,'RENDERED'); b=a.anchors[0]; np.testing.assert_array_equal(a.audio[b-480:b+481],x[36000-480:36000+481]); q=uniform_peak_cap(a.audio,-6); self.assertEqual(q.status,'RENDERED'); self.assertEqual(len(q.audio),round(len(x)*1.1)); self.assertLessEqual(peak_grid(q.audio),10**(-6/20)); self.assertFalse(np.array_equal(q.audio[b-480:b+481],x[36000-480:36000+481])) # downstream gain invalidates prior bit-exact claim
