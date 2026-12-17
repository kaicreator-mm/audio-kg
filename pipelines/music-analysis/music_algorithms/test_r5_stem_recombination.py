"""Analytic fixture regression for pitch -> fresh observation -> phrase gain."""
import unittest
from unittest.mock import patch

import numpy as np

from music_algorithms.r46_expression_dynamics import shape_generated
from music_algorithms.r46_pitch_routes import compare_generated
from music_algorithms.r5_native_output_guard import pcm_pin, seal
from music_algorithms.r5_stem_recombination import recombine_preview
from music_algorithms.r5_vocal_song_packet import observe_song
from music_algorithms.test_r46_pitch_observe import fixture, measured_contour

RATE = 48000
SPAN = [4800, 43200]
PROTECTED = [[0,4800],[43200,48000]]


def stereo(v):
    # Explicit dual-mono fixture mapping only; no stereo downmix/projection.
    return np.column_stack((v,v)).astype('<f4')


def generated():
    v = stereo(fixture(25))
    t = np.arange(RATE)/RATE
    other = np.column_stack((.12*np.sin(2*np.pi*330*t),
                             .09*np.sin(2*np.pi*440*t+.3))).astype('<f4')
    return v+other,v,other


def preview(mix,v,o,z,**overrides):
    params = dict(rate=RATE,clock_id='generated-native-48000',
                  expected_pins={k:pcm_pin(x) for k,x in
                                 dict(mix=mix,vocal=v,accompaniment=o,revised_vocal=z).items()},
                  footprint=[SPAN],editable=[SPAN],protected=PROTECTED,unknown=[])
    params.update(overrides)
    return recombine_preview(mix,v,o,z,**params)


class StemRecombinationTest(unittest.TestCase):
    def test_pitch_then_reobserve_and_phrase_gain(self):
        mix,v,o=generated()
        mono=v[:,0].copy()
        y,p=compare_generated(mono,*SPAN,220,editable=tuple(SPAN),
                              protected=PROTECTED,generated_dev=True)
        self.assertEqual(p['state'],'RENDERED_GENERATED',p)
        self.assertEqual(p['selected'],'FRACTIONAL_PSOLA')
        first,receipt=preview(mix,v,o,stereo(y))
        self.assertEqual(receipt['state'],'CONSISTENT_UNQUALIFIED',receipt)
        # Actual fresh B02 observation from the first-stage PCM, not stale
        # original note tracks. Independent analytic contour verifies target.
        b=observe_song(first,RATE,clock_id='generated-intermediate',
                       expected_mix_sha256=pcm_pin(first),vocal=stereo(y),
                       other=o,expected_stem_hashes=[pcm_pin(stereo(y)),pcm_pin(o)])
        self.assertEqual(b['state'],'OBSERVATION',b.get('reason'))
        self.assertEqual(b['source_pcm_sha256'],receipt['output_pcm_sha256'])
        c0,d0=measured_contour(mono); c1,d1=measured_contour(y)
        self.assertLess(abs(c1),5)
        self.assertLess(abs(d1-d0),10)

        knots=[(4800,0),(19200,2),(33600,-2),(43199,0)]
        def fixture_binding(q):
            return (q['source_sha256']==pcm_pin(y)
                    and q['clock_id']=='generated-intermediate'
                    and q['scope']=='GENERATED_ONLY'
                    and q['support']==tuple(SPAN)
                    and q['knots']==tuple(knots))
        z,g=shape_generated(y,support=SPAN,knots=knots,protected=PROTECTED,
                             clock_id='generated-intermediate',expected_sha256=pcm_pin(y),
                             authorize_curve=fixture_binding,generated_dev=True)
        self.assertEqual(g['state'],'RENDERED_GENERATED',g)
        c2,d2=measured_contour(z)
        self.assertLess(abs(c2-c1),1)
        self.assertLess(abs(d2-d1),1)
        db=lambda a,b:float(20*np.log10(np.linalg.norm(z[a:b].astype(float))/
                                       np.linalg.norm(y[a:b].astype(float))))
        self.assertGreater(db(18720,19680),1.95)
        self.assertLess(db(33120,34080),-1.95)

        final,r=preview(mix,v,o,stereo(z))
        self.assertEqual(r['state'],'CONSISTENT_UNQUALIFIED',r)
        self.assertFalse(r['edit_eligible']);self.assertFalse(r['execution_authority'])
        self.assertLessEqual(r['output_peak']['conservative_peak_db'],-1)
        self.assertEqual(r['source_pins']['accompaniment'],pcm_pin(o))
        for a,b in PROTECTED:
            self.assertEqual(final[a:b].tobytes(),mix[a:b].tobytes())
        self.assertLessEqual(r['residual_drift_max_abs'],4*np.finfo(np.float32).eps)
        body=dict(r);rid=body.pop('receipt_id');self.assertEqual(seal(body),rid)
        print('pitch cents %.3f -> %.3f -> %.3f; vibrato %.3f -> %.3f -> %.3f; gain %.3f/%.3f dB; peak %.3f dB; residual %.3g' %
              (c0,c1,c2,d0,d1,d2,db(18720,19680),db(33120,34080),r['output_peak']['conservative_peak_db'],r['residual_drift_max_abs']))

    def test_native_44100_single_channel_delta(self):
        rate=44100;t=np.arange(rate)/rate
        v=np.column_stack((.15*np.sin(2*np.pi*220*t),
                            .2*np.sin(2*np.pi*240*t))).astype('<f4')
        o=np.column_stack((.1*np.sin(2*np.pi*330*t),
                            .1*np.sin(2*np.pi*440*t))).astype('<f4')
        mix=v+o;z=v.copy();z[4000:8000,0]*=.8
        out,r=preview(mix,v,o,z,rate=rate,clock_id='generated-native-44100',
                      footprint=[[4000,8000]],editable=[[4000,8000]],
                      protected=[[0,4000],[8000,rate]])
        self.assertEqual(r['state'],'CONSISTENT_UNQUALIFIED',r)
        self.assertEqual(out[:,1].tobytes(),mix[:,1].tobytes())
        self.assertEqual(out[:4000].tobytes(),mix[:4000].tobytes())
        self.assertEqual(out[8000:].tobytes(),mix[8000:].tobytes())
        self.assertEqual(r['geometry']['rate'],rate)

    def test_noop_preserves_signed_zero(self):
        mix,v,o=generated()
        mix[0,0]=-0.;v[0,0]=0.;o[0,0]=0.
        # Set all three to a genuine zero at a protected position.
        out,r=preview(mix,v,o,v.copy())
        self.assertEqual(r['state'],'NO_CHANGE_UNQUALIFIED')
        self.assertEqual(out.tobytes(),mix.tobytes())

    def test_footprint_refuses_outside_edit(self):
        mix,v,o=generated();z=v.copy();z[99,0]=.1
        out,r=preview(mix,v,o,z)
        self.assertEqual(r['reason'],'VOCAL_CHANGED_OUTSIDE_FOOTPRINT')
        self.assertEqual(out.tobytes(),mix.tobytes())

    def test_protected_or_unknown_footprint(self):
        mix,v,o=generated();z=v.copy()
        for k in ('protected','unknown'):
            with self.subTest(k=k):
                out,r=preview(mix,v,o,z,**{k:[[10000,11000]]})
                self.assertEqual(r['reason'],'PROTECTED_OR_UNKNOWN_INFLUENCE')
                self.assertEqual(out.tobytes(),mix.tobytes())

    def test_nonclosing_stems_are_refused(self):
        mix,v,o=generated();o[100,0]+=.001
        out,r=preview(mix,v,o,v.copy())
        self.assertEqual(r['reason'],'ORIGINAL_MIXTURE_RESIDUAL')
        self.assertEqual(out.tobytes(),mix.tobytes())

    def test_stale_pin(self):
        mix,v,o=generated()
        out,r=preview(mix,v,o,v.copy(),expected_pins={})
        self.assertEqual(r['reason'],'STEM_PIN')
        self.assertEqual(out.tobytes(),mix.tobytes())

    def test_recombined_peak_rolls_back(self):
        mix,v,o=generated();z=v.copy();z[20000:21000]=1.05
        out,r=preview(mix,v,o,z)
        self.assertEqual(r['reason'],'OUTPUT_PEAK')
        self.assertEqual(out.tobytes(),mix.tobytes())

    def test_meter_failure_rolls_back(self):
        mix,v,o=generated();z=v.copy();z[10000]*=.5
        with patch('music_algorithms.r5_stem_recombination.measure',side_effect=ValueError('unknown')):
            out,r=preview(mix,v,o,z)
        self.assertEqual(r['reason'],'OUTPUT_PEAK_UNAVAILABLE')
        self.assertEqual(out.tobytes(),mix.tobytes())


if __name__=='__main__': unittest.main()
