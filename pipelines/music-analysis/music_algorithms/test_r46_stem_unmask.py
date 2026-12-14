import unittest
import numpy as np
from .r46_section_contrast import sha,canon,clock
from .r46_stem_unmask import render_generated
class UnmaskTests(unittest.TestCase):
    def setUp(self):
        t=np.arange(192000)/48000;self.t=t
        self.lead=np.column_stack((.12*np.sin(2*np.pi*3000*t)+.07*np.sin(2*np.pi*440*t),.1*np.sin(2*np.pi*3000*t+.2)+.06*np.sin(2*np.pi*440*t))).astype('<f4')
        self.bed=np.column_stack((.21*np.sin(2*np.pi*3000*t+.7)+.10*np.sin(2*np.pi*880*t),.18*np.sin(2*np.pi*3000*t+.8)+.09*np.sin(2*np.pi*880*t+.4))).astype('<f4')
        self.c=dict(rate=48000,support=[48000,144000],protected=[[0,48000],[144000,192000]],transients=[[10000,10500]],role='GENERATED_INDEPENDENT_STEMS',intent='LEAD_BAND_UNMASK')
        self.bind()
    def bind(self):
        self.mix=(self.lead.astype(float)+self.bed.astype(float)).astype('<f4')
        self.c.update(clock_id=clock(self.mix,48000),source_sha256=sha(self.mix.tobytes()),lead_sha256=sha(self.lead.tobytes()),bed_sha256=sha(self.bed.tobytes()))
    def call(self,**kw):
        args=dict(authorize=lambda *a:True,generated_dev=True);args.update(kw)
        return render_generated(self.mix,self.lead,self.bed,self.c,sha(canon(self.c)),**args)
    def test_actual(self):
        y,r=self.call();self.assertEqual(r['state'],'RENDERED_GENERATED',r)
        self.assertGreater(min(r['improvement_db']),1.8)
        self.assertEqual(y[:48000].tobytes(),self.mix[:48000].tobytes());self.assertEqual(y[144000:].tobytes(),self.mix[144000:].tobytes())
        self.assertEqual(sha(self.lead.tobytes()),self.c['lead_sha256'])
        print('unmask',r)
    def test_missing(self):
        y,r=render_generated(self.mix,None,self.bed,self.c,sha(canon(self.c)),authorize=lambda *a:True,generated_dev=True)
        self.assertEqual(r['reason'],'MISSING_INDEPENDENT_STEMS');self.assertEqual(y.tobytes(),self.mix.tobytes())
    def test_estimated(self):
        self.c['role']='ESTIMATED_CENTER_CHANNEL';self.assertEqual(self.call()[1]['reason'],'STEM_PROVENANCE')
    def test_composition(self):
        self.mix[48001,0]+=.01;self.c.update(clock_id=clock(self.mix,48000),source_sha256=sha(self.mix.tobytes()))
        self.assertEqual(self.call()[1]['reason'],'COMPOSITION_MISMATCH')
    def test_no_conflict(self):
        self.lead[:]=0;self.bind();y,r=self.call();self.assertEqual(r['reason'],'NO_OBSERVED_CONFLICT');self.assertEqual(y.tobytes(),self.mix.tobytes())
    def test_transient(self):
        self.c['transients'].append([60000,60100]);self.assertEqual(self.call()[1]['reason'],'PROTECTED_OR_TRANSIENT_SUPPORT')
    def test_protection(self):
        self.c['protected'].append([60000,60100]);self.assertEqual(self.call()[1]['reason'],'PROTECTED_OR_TRANSIENT_SUPPORT')
    def test_authority(self):
        def fail(*a):raise RuntimeError('injected')
        self.assertEqual(self.call(authorize=fail)[1]['reason'],'AUTHORITY')
    def test_rate_clock(self):
        self.c['rate']=44100;self.assertEqual(self.call()[1]['reason'],'SAMPLE_RATE')
        self.c['rate']=48000;self.c['clock_id']='bad';self.assertEqual(self.call()[1]['reason'],'SOURCE_CLOCK')
    def test_scope(self):self.assertEqual(self.call(generated_dev=False)[1]['reason'],'GENERATED_SCOPE')
if __name__=='__main__':unittest.main()
