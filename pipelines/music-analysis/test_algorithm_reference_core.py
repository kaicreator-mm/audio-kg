"""Independent numerical controls for the existing R8.1 core modules.
Synthetic PCM and labeled analytic controls, not real-song accuracy claims.
"""
import io
import math
import unittest
import wave
from fractions import Fraction
import numpy as np
from music_algorithms import (alignment, acoustic_frames, channel, encoding,
                              harmony, periodicity, resampling, rhythm,
                              separation, waveform)


def tone(rate, hz, seconds=1):
    return np.sin(2*np.pi*hz*np.arange(rate*seconds)/rate)


class CoreReferenceTests(unittest.TestCase):
    def test_pcm16_independent_quantization(self):
        x=np.array([[-1.2,1.2],[-1,1],[-.5,.5],[-.5/32768,.5/32768],[-1.5/32768,1.5/32768]],dtype='<f4')
        raw,meta=encoding.encode_pcm16(x,44100)
        with wave.open(io.BytesIO(raw),'rb') as f:
            self.assertEqual((f.getframerate(),f.getnframes(),f.getnchannels(),f.getsampwidth()),(44100,5,2,2))
            q=np.frombuffer(f.readframes(5),dtype='<i2')
        np.testing.assert_array_equal(q,[-32768,32767,-32768,32767,-16384,16384,0,0,-2,2])
        self.assertEqual(meta['clipped_samples'],3)
        self.assertEqual(len(raw),64)
        with self.assertRaises(ValueError):encoding.encode_pcm16(x,44100,max_bytes=63)

    def test_resampling_exact_length_and_identity(self):
        for n in [3,5,7,101,44101]:
            for r,s in [(48000,24000),(44100,16000),(16000,44100),(16000,16000)]:
                x=np.zeros((n,2),dtype='<f4');x[:,0]=.25
                m=round(Fraction(n*s,r))
                y,_=resampling.resample_pcm(x,r,s)
                self.assertEqual(y.shape,(m,2));self.assertEqual(y.dtype,np.dtype('<f4'))
                self.assertFalse(y[:,1].any())
                if r==s:np.testing.assert_array_equal(y,x)
        with self.assertRaises(ValueError):resampling.resample_pcm(x,16000,16000,max_bytes=8)

    def test_resampling_passband_and_alias(self):
        x=np.column_stack([.4*tone(48000,440),.4*tone(48000,12000)]).astype('<f4')
        y,_=resampling.resample_pcm(x,48000,16000)
        core=y[1600:-1600];ref=.4*tone(16000,440)[1600:-1600]
        rms=lambda v: math.sqrt(np.mean(v.astype('float64')**2))
        self.assertLess(rms(core[:,0]-ref)/rms(ref),.01)
        self.assertLess(rms(core[:,1])/rms(ref),.01)
        print('RESAMPLE relative_error',rms(core[:,0]-ref)/rms(ref),'alias_ratio',rms(core[:,1])/rms(ref))

    def test_waveform_and_acoustic_tail(self):
        x=np.array([[-1,1],[.5,-.5],[1.25,0],[0,0]],dtype='<f4')
        q=waveform.describe(x)
        self.assertEqual((q['peak'],q['above_full_scale'],q['sample_values']),(1.25,1,8))
        self.assertAlmostEqual(q['rms'],math.sqrt((2+.5+1.25**2)/8))
        y=np.concatenate([np.full((8000,2),.25,dtype='<f4'),np.full((17,2),-.5,dtype='<f4')])
        z=acoustic_frames.measure(y,8000)
        np.testing.assert_array_equal(z['start_frame'],[0,8000])
        np.testing.assert_array_equal(z['end_frame'],[8000,8017])
        np.testing.assert_array_equal(z['rms_linear'],[.25,.5])
        np.testing.assert_array_equal(z['peak_linear'],[.25,.5])
        with self.assertRaises(ValueError):waveform.describe(np.array([[np.nan]]))

    def test_channel_projection(self):
        for x,expected in [([[.5,.5],[-.5,-.5]],1),([[.5,-.5],[-.5,.5]],0),([[.5,0],[-.5,0]],.5)]:
            y,m=channel.mean_mono(np.array(x,dtype='<f4'))
            np.testing.assert_array_equal(y,np.array(x).mean(axis=1))
            self.assertAlmostEqual(m['retained_energy_ratio'],expected)
        _,m=channel.mean_mono(np.zeros((2,2),dtype='<f4'))
        self.assertIsNone(m['retained_energy_ratio'])

    def test_alignment_signed_lags_and_silent_channel(self):
        rng=np.random.default_rng(1234);a=np.zeros((4096,2));a[128:-128]=rng.normal(size=(3840,2))
        b=np.column_stack([np.roll(a[:,0],13),np.roll(a[:,1],-21)])
        z=alignment.correlate_channels(a,b,40,start=500)
        self.assertEqual([r['peak_lag_frames'] for r in z],[13,-21])
        self.assertTrue(all(r['peak_correlation']>.999 for r in z))
        self.assertTrue(all((r['start_frame'],r['end_frame'])==(500,4596) for r in z))
        a[:,1]=b[:,1]=0
        self.assertEqual([r['channel'] for r in alignment.correlate_channels(a,b,40)],[0])
        with self.assertRaises(ValueError):alignment.correlate_channels(a,b,4096)

    def test_si_sdr_orthogonal_error_and_states(self):
        r=np.array([1,-1,1,-1.])[:,None];n=np.array([1,1,-1,-1.])[:,None]
        for gain in [.25,2,-3]:
            z=separation.si_sdr(r,gain*(r+.1*n))
            self.assertEqual(z['state'],'MEASURED');self.assertAlmostEqual(z['db'],20,places=10)
        for a,b,state in [(r,2*r,'PERFECT_SCALE_MATCH'),(r,0*r,'SILENT_ESTIMATE'),(0*r,r,'SILENT_REFERENCE'),(r,n,'NO_PROJECTION')]:
            self.assertEqual(separation.si_sdr(a,b),dict(state=state,db=None))

    def test_reconstruction_not_separation_truth(self):
        a=np.array([1,-1,1,-1.])[:,None];b=np.array([1,1,-1,-1.])[:,None];o=np.zeros_like(a)
        refs=dict(vocals=a,bass=b,drums=o,other=o)
        swapped=dict(vocals=b,bass=a,drums=o,other=o)
        z=separation.evaluate(a+b,swapped)
        self.assertEqual(z['reconstruction']['relative_residual'],0)
        self.assertEqual(z['reference_state'],'NOT_ASSESSED')
        z=separation.evaluate(a+b,swapped,refs)
        self.assertEqual(z['stems']['vocals']['si_sdr']['state'],'NO_PROJECTION')
        self.assertEqual(z['acceptedClaims'],0)
        with self.assertRaises(ValueError):separation.evaluate(a+b+.1,swapped,refs)

    def test_all_24_triad_templates_and_abstention(self):
        for root in range(12):
            for name,third in [('maj',4),('min',3)]:
                x=np.zeros((12,3));x[[root,(root+third)%12,(root+7)%12],:]=1
                self.assertEqual(harmony.predict_chords(x,[(0,3)],1),[(0,3,(root,name))])
        for x in [np.zeros((12,3)),np.ones((12,3))]:
            self.assertEqual(harmony.predict_chords(x,[(0,3),(4,5)],1),[(0,3,None),(4,5,None)])

    def test_rhythm_known_route_decisions(self):
        c=dict(sample_rate_hz=16000,frame_count=160000);beats=list(range(0,160000,8000))
        p=lambda bpm,ac:dict(bpm=bpm,autocorrelation=ac)
        cases=[(beats,[p(120,.8)],'CONSISTENT_PULSE'),(beats,[p(120,.8),p(60,.75)],'HALF_DOUBLE_AMBIGUITY'),(beats,[p(90,.8)],'GRID_PERIODICITY_CONFLICT'),(beats,[p(120,.2)],'INSUFFICIENT_PULSE'),([0,8000,16000,24000,40000,48000,64000,72000],[p(120,.8)],'IRREGULAR_GRID')]
        for b,q,reason in cases:
            z=rhythm.choose(c,b,q);self.assertEqual(z['reason'],reason)
            self.assertEqual(z['windows'][0][0],0);self.assertEqual(z['windows'][-1][1],c['frame_count'])
            self.assertTrue(all(x[1]==y[0] for x,y in zip(z['windows'],z['windows'][1:])))
            self.assertEqual(z['route'],'BEAT_SYNC_CQT' if reason=='CONSISTENT_PULSE' else 'FIXED_CQT_CANDIDATE')

    def test_periodicity_actual_pulse_pcm_and_silence(self):
        r=16000;x=np.zeros((r*12,2),dtype='<f4');burst=(np.hanning(160)*tone(r,1000)[:160]).astype('<f4')
        for a in range(0,len(x),r//2):x[a:a+160,0]=burst;x[a:a+160,1]=-burst
        z=periodicity.candidates(x,r)
        self.assertTrue(any(abs(v['bpm']-120)<3 for v in z),z)
        self.assertEqual(periodicity.candidates(np.zeros_like(x),r),[])
        print('PERIODICITY',z)


if __name__=='__main__':unittest.main(verbosity=2)
