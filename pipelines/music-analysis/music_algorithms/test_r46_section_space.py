import unittest
import numpy as np
from .r46_section_contrast import sha,canon,clock
from .r46_section_space import render_generated,recurrence_advisory
class SpaceTests(unittest.TestCase):
    def setUp(self):
        t=np.arange(192000)/48000
        m=.15*np.sin(2*np.pi*220*t);s=.045*np.sin(2*np.pi*440*t)
        self.x=np.column_stack((m+s,m-s)).astype('<f4')
        self.c=dict(rate=48000,clock_id=clock(self.x,48000),source_sha256=sha(self.x.tobytes()),baseline=[0,48000],target=[96000,144000],contrast_delta_db=0,width_delta_db=1.25,protected=[[0,96000],[144000,192000]],role='GENERATED_EXPLICIT_SECTIONS',section_evidence='CALLER_EXPLICIT')
    def call(self,**kw):
        args=dict(authorize=lambda *a:True,generated_dev=True);args.update(kw)
        return render_generated(self.x,self.c,sha(canon(self.c)),**args)
    def test_actual(self):
        y,r=self.call();self.assertEqual(r['state'],'RENDERED_GENERATED',r)
        self.assertAlmostEqual(r['width_change_db'],1.25,places=5)
        self.assertLessEqual(r['mono_mid_error'],2e-7);self.assertEqual(y[:96000].tobytes(),self.x[:96000].tobytes());self.assertEqual(y[144000:].tobytes(),self.x[144000:].tobytes())
        print('space',r)
    def test_narrow(self):
        self.c['width_delta_db']=-1.5;y,r=self.call();self.assertEqual(r['state'],'RENDERED_GENERATED',r);self.assertAlmostEqual(r['width_change_db'],-1.5,places=5)
    def test_correlation(self):
        t=np.arange(len(self.x))/48000;m=.15*np.sin(2*np.pi*220*t);s=.13*np.sin(2*np.pi*440*t)
        self.x=np.column_stack((m+s,m-s)).astype('<f4');self.c.update(clock_id=clock(self.x,48000),source_sha256=sha(self.x.tobytes()))
        y,r=self.call();self.assertEqual(r['reason'],'CORRELATION_GUARD');self.assertEqual(y.tobytes(),self.x.tobytes())
    def test_mono(self):
        self.x[:,1]=self.x[:,0];self.c.update(clock_id=clock(self.x,48000),source_sha256=sha(self.x.tobytes()))
        self.assertEqual(self.call()[1]['reason'],'UNOBSERVABLE_SPACE')
    def test_protection(self):
        self.c['protected'].append([110000,120000]);self.assertEqual(self.call()[1]['reason'],'PROTECTED_TARGET')
    def test_clock(self):
        self.c['clock_id']='bad';self.assertEqual(self.call()[1]['reason'],'SOURCE_CLOCK')
    def test_authority(self):
        def fail(*a):raise RuntimeError('injected')
        y,r=self.call(authorize=fail);self.assertEqual(r['reason'],'AUTHORITY');self.assertEqual(y.tobytes(),self.x.tobytes())
    def test_repeat_not_section(self):
        self.c['section_evidence']='REPETITION_ONLY';self.assertEqual(self.call()[1]['reason'],'UNKNOWN_SECTION_ROLE')
    def test_separate_route(self):
        self.c['contrast_delta_db']=1;self.assertEqual(self.call()[1]['reason'],'SEPARATE_DYNAMIC_ROUTE')
    def test_recurrence(self):
        rate=44100;t=np.arange(10*rate)/rate
        a=np.column_stack((.12*np.sin(2*np.pi*220*t),.08*np.sin(2*np.pi*220*t+.2))).astype('<f4')
        b=np.column_stack((.12*np.sin(2*np.pi*880*t),.08*np.sin(2*np.pi*880*t+.2))).astype('<f4')
        x=np.concatenate((a,b,a));p=sha(x.tobytes());s='a'*64;decoder='generated fixture'
        c=sha(canon(dict(source_sha256=s,pcm_sha256=p,rate=rate,channels=2,frames=len(x),decoder=decoder,format='f32le',no_resampling=True)))
        q=recurrence_advisory(x,rate=rate,source_sha256=s,pcm_sha256=p,clock_id=c,decoder=decoder)
        self.assertEqual(q['state'],'ADVISORY_ONLY');self.assertEqual(q['candidate_count'],1);self.assertEqual(q['best'][0]['starts_seconds'],[0,20]);self.assertEqual(q['best'][0]['distance_db'],0);self.assertEqual(q['hook_truth'],'UNKNOWN');self.assertFalse(q['execution_authority'])
        self.assertEqual(recurrence_advisory(x,rate=rate,source_sha256=s,pcm_sha256=p,clock_id='bad',decoder=decoder)['reason'],'CLOCK_PIN')
        self.assertEqual(sha(x.tobytes()),p)
if __name__=='__main__':unittest.main()
