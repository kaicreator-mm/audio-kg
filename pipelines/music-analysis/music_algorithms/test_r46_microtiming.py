import unittest
import numpy as np
from .r46_microtiming import render_generated,digest,generated_clock

def fixture():
    t=np.arange(96000)/48000
    x=(.14*np.sin(2*np.pi*220*t)+.04*np.cos(2*np.pi*440*t)).astype('<f4')
    for k in (30000,66000):x[k]=.75
    return x

class TimingTests(unittest.TestCase):
    def setUp(self):self.x=fixture()
    def call(self,**kw):
        a=dict(rate=48000,clock_id=generated_clock(self.x,48000),expected_sha256=digest(self.x),support=(9600,86400),anchors=((30000,31920),(66000,64560)),protected=((0,9600),(86400,96000)),authorize=lambda r:True,generated_dev=True)
        a.update(kw);return render_generated(self.x,**a)
    def test_actual(self):
        y,r=self.call();self.assertEqual(r['state'],'RENDERED_GENERATED',r)
        self.assertEqual(r['transient_error_samples'],[0,0])
        self.assertEqual(y.shape,self.x.shape)
        self.assertEqual(y[:9600].tobytes(),self.x[:9600].tobytes())
        self.assertEqual(y[86400:].tobytes(),self.x[86400:].tobytes())
        self.assertEqual(y[31439:32402].tobytes(),self.x[29519:30482].tobytes())
        self.assertEqual(y[64079:65042].tobytes(),self.x[65519:66482].tobytes())
        print('actual timing',r['anchors'],r['transient_error_samples'],r['peak4x'])
    def test_unknown(self):self.assertEqual(self.call(anchors=[])[1]['reason'],'UNKNOWN_ANCHORS')
    def test_identity(self):
        y,r=self.call(anchors=((30000,30000),));self.assertEqual(r['state'],'NO_CHANGE');self.assertEqual(y.tobytes(),self.x.tobytes())
    def test_protected(self):
        y,r=self.call(protected=((20000,21000),));self.assertEqual(r['reason'],'PROTECTED_SUPPORT');self.assertEqual(y.tobytes(),self.x.tobytes())
    def test_unmarked(self):
        self.x[18000]=.8;y,r=self.call();self.assertEqual(r['reason'],'UNMARKED_ABRUPT_EVENT');self.assertEqual(y.tobytes(),self.x.tobytes())
    def test_bound(self):self.assertEqual(self.call(anchors=((30000,32000),))[1]['reason'],'ANCHOR_GEOMETRY')
    def test_gap(self):self.assertEqual(self.call(anchors=((12000,13000),))[1]['reason'],'GAP_SUPPORT')
    def test_authority(self):self.assertEqual(self.call(authorize=lambda r:False)[1]['reason'],'AUTHORITY')
    def test_binding(self):
        self.assertEqual(self.call(expected_sha256='bad')[1]['reason'],'SOURCE_BINDING')
        self.assertEqual(self.call(generated_dev=False)[1]['reason'],'GENERATED_SCOPE')
    def test_rate_clock(self):
        req=[]
        y,r=self.call(authorize=lambda q:req.append(q) or True)
        self.assertEqual(r['state'],'RENDERED_GENERATED')
        self.assertEqual(req[0]['rate'],48000)
        self.assertEqual(req[0]['clock_id'],generated_clock(self.x,48000))
        self.assertEqual(r['rate'],48000)
        y,r=self.call(rate=44100,clock_id=generated_clock(self.x,44100))
        self.assertEqual(r['reason'],'SAMPLE_RATE');self.assertEqual(y.tobytes(),self.x.tobytes())
        y,r=self.call(clock_id=generated_clock(self.x,44100))
        self.assertEqual(r['reason'],'CLOCK_BINDING');self.assertEqual(y.tobytes(),self.x.tobytes())
if __name__=='__main__':unittest.main()
