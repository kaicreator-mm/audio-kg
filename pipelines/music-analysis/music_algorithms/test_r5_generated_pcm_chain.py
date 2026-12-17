"""Generated PCM integration regression; no source intake or production entrypoint."""
import copy
import unittest

import numpy as np

from music_algorithms.r46_mix_headroom import render_generated
from music_algorithms.r5_acoustic_defect_map import defect_map
from music_algorithms.r5_native_output_guard import compare_native, pcm_pin
from music_algorithms.r5_refinement_plan import plan_refinement
from music_algorithms.r5_vocal_song_packet import observe_song


def _fixture(rate, scale):
    # Independent analytic components, never file-backed or user-provided.
    t = np.arange(rate, dtype=np.float64) / rate
    v = np.column_stack((.58*np.sin(2*np.pi*220*t),
                         .55*np.sin(2*np.pi*220*t)))
    o = np.column_stack((.50*np.sin(2*np.pi*330*t + .4),
                         .47*np.sin(2*np.pi*330*t + .4)))
    v, o = (np.asarray(z*scale, dtype='<f4') for z in (v, o))
    return v+o, v, o


def _plan(x, v, o, rate):
    clock = 'generated-regression-' + str(rate)
    a = defect_map(x, rate, expected_pcm_sha256=pcm_pin(x), clock_id=clock)
    b = observe_song(x, rate, expected_mix_sha256=pcm_pin(x), clock_id=clock,
                     vocal=v, other=o,
                     expected_stem_hashes=[pcm_pin(v), pcm_pin(o)])
    return a, b, plan_refinement(a, b)


class GeneratedPcmChainTests(unittest.TestCase):
    def _exercise(self, rate):
        x, v, o = _fixture(rate, 1)
        original = x.copy()
        a, b, bundle = _plan(x, v, o, rate)
        self.assertEqual(b['state'], 'OBSERVATION')
        self.assertEqual(b['coverage']['accounted_frames'], rate)
        self.assertTrue(b['chunks'][0]['observation']['events'])
        self.assertEqual(bundle['state'], 'HOLD')
        self.assertEqual(len(bundle['proposal']['nodes']), 1)
        row = bundle['manifest']['rows'][0]
        self.assertEqual(row['reason'], 'ACTUAL_ROUTE_QUALIFICATION_REQUIRED')
        gain = row['parameters']['proposed_gain_db']
        self.assertLess(gain, 0)
        self.assertGreaterEqual(gain, -3)
        self.assertEqual(bundle['joined']['planned_native_footprint'], [[0, rate]])

        # Exercise the inherited generated-only renderer, not the held recipe.
        # The fixture-specific callback binds the meter and exact scalar; it is
        # not authorization of recorded songs, held contexts, or other routes.
        def fixture_matches(p):
            return (p['measurement'] == a['peak_measurement']
                    and p['clock_id'] == a['clock_id']
                    and abs(p['gain_db']-gain) <= 1e-8)
        y, result = render_generated(
            x, rate=rate, clock_id=a['clock_id'],
            expected_pcm_sha256=pcm_pin(x), authorize=fixture_matches,
            generated_dev=True)
        self.assertEqual(result['state'], 'RENDERED_GENERATED')
        self.assertLessEqual(result['output_measurement']['conservative_peak_db'], -1)
        self.assertEqual(result['output_measurement']['pcm_sha256'], pcm_pin(y))
        expected = (x.astype(np.float64)*10**(gain/20)).astype('<f4')
        np.testing.assert_array_equal(y.view('<u4'), expected.view('<u4'))
        np.testing.assert_array_equal(x.view('<u4'), original.view('<u4'))
        self.assertEqual(x.shape, y.shape)

        def compare(candidate, **kwargs):
            clock_map = dict(kind='IDENTITY_NATIVE', origin_clock_id=a['clock_id'],
                             origin_pcm_sha256=pcm_pin(x),
                             output_pcm_sha256=pcm_pin(candidate),
                             geometry=a['geometry'])
            return compare_native(
                x, candidate, joined=bundle['joined'],
                expected_candidate_sha256=pcm_pin(candidate), clock_map=clock_map,
                **kwargs)
        witness = compare(y, editable=[[0, rate]], protected=[], unknown=[])
        self.assertEqual(witness['state'], 'CONSISTENT_UNQUALIFIED')
        self.assertGreater(witness['changed_frames'], 0)
        self.assertFalse(witness['execution_authority'])
        self.assertFalse(witness['edit_eligible'])
        self.assertFalse(bundle['execution_authority'])
        self.assertFalse(bundle['edit_eligible'])
        # Global scalar influence cannot pass an unresolved or protected span.
        for key in ('protected', 'unknown'):
            maps = dict(editable=[[0, rate]], protected=[], unknown=[])
            maps[key] = [[rate//4, rate//2]]
            self.assertEqual(compare(y, **maps)['reason'],
                             'PROTECTED_OR_UNKNOWN_INFLUENCE')

    def test_44100_generated_pcm_chain(self):
        self._exercise(44100)

    def test_48000_generated_pcm_chain(self):
        self._exercise(48000)

    def test_low_peak_full_observation_holds_context(self):
        x, v, o = _fixture(48000, .5)
        a, b, bundle = _plan(x, v, o, 48000)
        self.assertLess(a['peak_measurement']['conservative_peak_db'], -1.1)
        self.assertEqual(b['state'], 'OBSERVATION')
        self.assertEqual(bundle['proposal']['nodes'], [])
        self.assertEqual(bundle['state'], 'HOLD')
        self.assertTrue(any(h['capability'] == 'VOCAL_PITCH'
                            for h in bundle['proposal']['held']))
        self.assertFalse(bundle['edit_eligible'])

    def test_meter_binding_rejects_stale_generated_proposal(self):
        x, v, o = _fixture(44100, 1)
        a, _, bundle = _plan(x, v, o, 44100)
        self.assertEqual(len(bundle['proposal']['nodes']), 1)
        shared = copy.deepcopy(a)
        shared['peak_measurement']['pcm_sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'EVENT_BINDING'):
            plan_refinement(shared)
        # Replace, rather than mutate, the meter object: the real B01 peak
        # event shares its feature mapping with the packet's measurement.
        a['peak_measurement'] = dict(a['peak_measurement'], pcm_sha256='0' * 64)
        with self.assertRaisesRegex(ValueError, 'PEAK_BINDING'):
            plan_refinement(a)

    def test_generated_route_gain_budget_abstains(self):
        x, v, o = _fixture(48000, 1.5)
        a, _, bundle = _plan(x, v, o, 48000)
        self.assertEqual(bundle['proposal']['nodes'], [])
        self.assertTrue(any(h['reason'] == 'REQUIRED_SCALAR_EXCEEDS_3_DB'
                            for h in bundle['proposal']['held']))
        self.assertEqual(bundle['state'], 'HOLD')
        self.assertFalse(bundle['execution_authority'])


if __name__ == '__main__':
    unittest.main()
