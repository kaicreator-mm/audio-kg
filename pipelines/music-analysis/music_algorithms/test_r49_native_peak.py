"""Known synthetic tests; no real-media qualification."""
import unittest
import numpy as np
from .r49_native_peak import render_fixture, pcm_pin, map_pin


def fixture(rate,seconds=1):
    t=np.arange(round(rate*seconds))/rate
    x=np.column_stack((.20*np.sin(2*np.pi*421*t),.13*np.sin(2*np.pi*631*t))).astype('<f4')
    indices=[rate//2]
    if seconds>2:
        seam=round(.005*rate)*128;indices += [seam-1,2*seam,len(x)-2]
    for p in indices:x[p]=[1.14,-.72]
    return x


def call(x,rate,allowed,**kw):
    p=pcm_pin(x)
    return render_fixture(x,rate,p,allowed,map_pin(rate,len(x),p,allowed),**kw)


class NativePeak(unittest.TestCase):
    def test_native_rates_and_scalar(self):
        for rate in (44100,48000):
            x=fixture(rate,3.03);p=pcm_pin(x);y,r=call(x,rate,[[0,len(x)]],synthetic_fixture=True)
            self.assertEqual(r['state'],'RENDERED_FIXTURE',r);self.assertLessEqual(r['output_peak'],10**(-1/20))
            self.assertEqual(y.shape,x.shape);self.assertEqual(pcm_pin(x),p)
            self.assertLess(r['changed_frames'],len(x)*.08)
            nz=np.abs(x)>1e-5;ratio=np.divide(y,x,out=np.ones_like(x),where=nz);both=nz.all(axis=1)
            self.assertLess(float(np.max(np.abs(ratio[both,0]-ratio[both,1]))),2e-7)
            self.assertGreater(float(np.mean(y.astype(float)**2)),float(np.mean((x.astype(float)*10**(-3/20))**2)))
            g=np.sum(x.astype(float)*y)/np.sum(x.astype(float)**2)
            self.assertGreater(float(np.max(np.abs(y-g*x))),.05)
            print('native',rate,r['changed_frames'],len(x),'peak_db',20*np.log10(r['input_peak']),20*np.log10(r['output_peak']),flush=True)

    def test_scope_and_stale(self):
        x=fixture(44100);p=pcm_pin(x);a=[[0,len(x)]];m=map_pin(44100,len(x),p,a)
        for pin,mp,scope,want in [(p,m,False,'FIXTURE_SCOPE'),('bad',m,True,'SOURCE_PIN'),(p,'bad',True,'MAP_PIN')]:
            y,r=render_fixture(x,44100,pin,a,mp,synthetic_fixture=scope)
            self.assertEqual(r['reason'],want);self.assertEqual(pcm_pin(y),p)

    def test_unknown_and_halo(self):
        x=fixture(44100);p=pcm_pin(x)
        for allowed in ([],[[22050,22051]]):
            y,r=call(x,44100,allowed,synthetic_fixture=True)
            self.assertEqual(r['reason'],'PROTECTED_OR_UNKNOWN');self.assertEqual(pcm_pin(y),p)
        y,r=call(x,44100,[[0,len(x)]],synthetic_fixture=True);self.assertEqual(r['state'],'RENDERED_FIXTURE')
        a,b=r['footprint'][0];y2,r2=call(x,44100,[[a+1,b]],synthetic_fixture=True)
        self.assertEqual(r2['reason'],'PROTECTED_OR_UNKNOWN');self.assertEqual(pcm_pin(y2),p)
        y2,r2=call(x,44100,[[a,b]],synthetic_fixture=True)
        self.assertEqual(r2['state'],'RENDERED_FIXTURE');self.assertEqual(pcm_pin(y2),pcm_pin(y))

    def test_budget_and_identity(self):
        x=fixture(48000);p=pcm_pin(x);y,r=call(x,48000,[[0,len(x)]],synthetic_fixture=True,max_cut_db=.5)
        self.assertEqual(r['reason'],'GAIN_BUDGET_OR_EMPTY');self.assertEqual(pcm_pin(y),p)
        q=x*.1;y,r=call(q,48000,[],synthetic_fixture=True)
        self.assertEqual(r['state'],'NO_CHANGE');self.assertEqual(pcm_pin(y),pcm_pin(q))

    def test_adjacent_peak_budget_refusal(self):
        for rate in (44100,48000):
            x=fixture(rate,3.03);seam=round(.005*rate)*128
            x[seam]=[1.14,-.72];p=pcm_pin(x)
            y,r=call(x,rate,[[0,len(x)]],synthetic_fixture=True)
            self.assertEqual(r['reason'],'GAIN_BUDGET_OR_EMPTY');self.assertEqual(pcm_pin(y),p)
            print('adjacent_peak_refusal',rate,r['required_cut_db'],flush=True)

    def test_invalid_geometry(self):
        x=fixture(44100);p=pcm_pin(x);y,r=call(x,32000,[[0,len(x)]],synthetic_fixture=True)
        self.assertEqual(r['reason'],'GEOMETRY');self.assertEqual(pcm_pin(y),p)

    def _long(self,rate,seconds):
        x=fixture(rate,seconds);p=pcm_pin(x);y,r=call(x,rate,[[0,len(x)]],synthetic_fixture=True)
        self.assertEqual(r['state'],'RENDERED_FIXTURE',r);self.assertEqual(y.shape,x.shape)
        self.assertEqual(pcm_pin(x),p);self.assertLessEqual(r['output_peak'],10**(-1/20))
        self.assertLess(r['changed_frames'],len(x)*.001)
        print('long',rate,len(x),'changed',r['changed_frames'],'peak_db',20*np.log10(r['output_peak']),flush=True)

    def test_long_44100(self):
        self._long(44100,165)

    def test_long_48000(self):
        self._long(48000,65)

if __name__=='__main__':unittest.main()
