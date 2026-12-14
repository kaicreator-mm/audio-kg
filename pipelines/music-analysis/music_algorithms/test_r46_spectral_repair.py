import unittest
import numpy as np
from scipy import signal
from .r46_masked_repair import sha,canon,clock,rms
from .r46_spectral_repair import render_generated
class SpectralTests(unittest.TestCase):
    def setUp(self):
        t=np.arange(48000)/48000
        self.clean=(.30*np.sin(2*np.pi*750*t)+.04*np.cos(2*np.pi*2250*t)).astype('<f4')
        _,_,z=signal.stft(self.clean.astype(float),fs=48000,nperseg=1024,noverlap=768)
        z[14:19,60:66]=0
        self.x=signal.istft(z,fs=48000,nperseg=1024,noverlap=768)[1][:len(t)].astype('<f4')
        self.c=dict(rate=48000,clock_id=clock(self.x,48000),source_sha256=sha(self.x.tobytes()),bins=[14,19],frames=[60,66],protected=[[0,14848],[17152,48000]],defect_evidence='KNOWN_INSERTED_SPECTRAL_DROPOUT',role='GENERATED_EXPLICIT_SPECTRAL_MASK')
        self.c['protected']=[[0,60*256-512],[(66-1)*256+512,48000]]
    def bind(self):self.c.update(clock_id=clock(self.x,48000),source_sha256=sha(self.x.tobytes()))
    def call(self,**kw):
        args=dict(authorize=lambda *a:True,generated_dev=True);args.update(kw)
        return render_generated(self.x,self.c,sha(canon(self.c)),**args)
    def test_actual(self):
        y,r=self.call();self.assertEqual(r['state'],'RENDERED_GENERATED',r)
        a,b=r['sample_support'];before=rms(self.x[a:b]-self.clean[a:b]);after=rms(y[a:b]-self.clean[a:b])
        self.assertLess(after,before);self.assertEqual(y[:a].tobytes(),self.x[:a].tobytes());self.assertEqual(y[b:].tobytes(),self.x[b:].tobytes())
        print('spectral',before,after,r)
    def test_wrong_mask_clean(self):
        self.x=(.30*np.sin(2*np.pi*773*np.arange(48000)/48000)).astype('<f4');self.bind()
        y,r=self.call();self.assertEqual(r['reason'],'NO_DROPOUT_WITNESS',r);self.assertEqual(y.tobytes(),self.x.tobytes())
    def test_boundary(self):
        self.x[:15000]=0;self.bind();self.assertEqual(self.call()[1]['reason'],'BOUNDARY_MISMATCH')
    def test_protected_halo(self):
        self.c['protected'].append([14850,14860]);self.assertEqual(self.call()[1]['reason'],'PROTECTED_SUPPORT')
    def test_unknown(self):
        self.c['defect_evidence']='SPECTRAL_ROUGHNESS_ONLY';self.assertEqual(self.call()[1]['reason'],'UNKNOWN_DEFECT')
    def test_scope(self):
        self.assertEqual(self.call(generated_dev=False)[1]['reason'],'GENERATED_SCOPE')
    def test_clock(self):
        self.c['clock_id']='bad';self.assertEqual(self.call()[1]['reason'],'SOURCE_CLOCK')
    def test_authority(self):
        def fail(*a):raise RuntimeError('injected')
        y,r=self.call(authorize=fail);self.assertEqual(r['reason'],'AUTHORITY');self.assertEqual(y.tobytes(),self.x.tobytes())
    def test_mask(self):
        self.c['bins']=[14,50];self.assertEqual(self.call()[1]['reason'],'MASK_SUPPORT')
if __name__=='__main__':unittest.main()
