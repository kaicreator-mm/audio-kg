import copy
import unittest
from music_algorithms.r5_refinement_plan import plan_refinement
from music_algorithms.r5_recipe_proposal import seal

S = 'a' * 64
C = 'fixture-clock'
G = dict(rate=44100, frames=88200, channels=2)


def acoustic(peak, events=()):
    return dict(schema='r5-b01-v1', source_pcm_sha256=S, clock_id=C,
                geometry=G, events=list(events),
                peak_measurement=dict(pcm_sha256=S, conservative_peak_db=peak, **G))


def event(family, support, source=S, clock=C):
    e = dict(family=family, support=support, halo=support,
             source_pcm_sha256=source, clock_id=clock, status='OBSERVED',
             intent='UNKNOWN', protection='UNKNOWN')
    e['id'] = seal(e)
    return e


def vocal(state='OBSERVATION', events=()):
    digest = 'b' * 64
    child_clock = 'fixture-child'
    packet = dict(schema='r5-b02-song-packet-v1', source_pcm_sha256=S,
                  clock_id=C, geometry=G, state=state, chunks=[])
    if state != 'HOLD':
        packet['chunks'] = [dict(native_support=[0, G['frames']],
            local_to_native_offset=0, child_pcm_sha256=digest,
            child_clock_id=child_clock, observation=dict(geometry=G,
                source_pcm_sha256=digest, clock_id=child_clock, events=list(events)))]
    return packet


class IntegrationTests(unittest.TestCase):
    def test_peak_margin(self):
        r = plan_refinement(acoustic(.7, [event('true_peak', [0, G['frames']])]), vocal())
        self.assertAlmostEqual(r['proposal']['nodes'][0]['parameters']['proposed_gain_db'], -1.9)
        self.assertEqual(r['manifest']['rows'][0]['reason'], 'ACTUAL_ROUTE_QUALIFICATION_REQUIRED')
        self.assertEqual(r['joined']['planned_native_footprint'], [[0, G['frames']]])
        self.assertEqual(r['state'], 'HOLD')
        self.assertFalse(r['execution_authority']); self.assertFalse(r['edit_eligible'])

    def test_margin_boundary(self):
        self.assertEqual(plan_refinement(acoustic(-1.1), vocal())['state'], 'NO_CHANGE')
        r = plan_refinement(acoustic(-1.05), vocal())
        self.assertAlmostEqual(r['proposal']['nodes'][0]['parameters']['proposed_gain_db'], -.15)
        self.assertEqual(r['manifest']['rows'][0]['reason'], 'ACTUAL_ROUTE_QUALIFICATION_REQUIRED')

    def test_margin_budget(self):
        r = plan_refinement(acoustic(1.9), vocal())
        self.assertEqual(r['proposal']['nodes'], [])
        self.assertEqual(r['proposal']['held'][0]['reason'], 'REQUIRED_SCALAR_EXCEEDS_3_DB')
        self.assertEqual(r['state'], 'HOLD')

    def test_missing_vocal(self):
        r = plan_refinement(acoustic(-2))
        self.assertEqual(r['state'], 'HOLD')
        self.assertEqual(r['proposal']['vocal_state'], 'MISSING')

    def test_mixed_only(self):
        self.assertEqual(plan_refinement(acoustic(-2), vocal('HOLD'))['state'], 'HOLD')

    def test_no_change(self):
        r = plan_refinement(acoustic(-2), vocal())
        self.assertEqual(r['state'], 'NO_CHANGE')
        self.assertEqual(r['manifest']['rows'], [])
        self.assertEqual(r['joined']['planned_native_footprint'], [])

    def test_unknown_peak(self):
        self.assertEqual(plan_refinement(acoustic(None), vocal())['state'], 'HOLD')

    def test_vocal_context(self):
        e = event('pitch', [100, 200], 'b'*64, 'fixture-child')
        r = plan_refinement(acoustic(-2), vocal(events=[e]))
        self.assertEqual(r['state'], 'HOLD')
        self.assertEqual(r['manifest']['held'][0]['capability'], 'VOCAL_PITCH')
        self.assertEqual(r['manifest']['rows'], [])

    def test_clock_drift(self):
        v = vocal(); v['clock_id'] = 'stale'
        self.assertRaisesRegex(ValueError, 'VOCAL_BINDING', plan_refinement, acoustic(-2), v)

    def test_ceiling_domain(self):
        self.assertRaisesRegex(ValueError, 'CEILING', plan_refinement, acoustic(-2), vocal(), ceiling_db=0)

    def test_determinism(self):
        a, v = acoustic(.7), vocal(); old = copy.deepcopy((a, v))
        r = plan_refinement(a, v)
        self.assertEqual(r, plan_refinement(a, v)); self.assertEqual((a,v), old)
        body = dict(r); pin = body.pop('bundle_id'); self.assertEqual(seal(body), pin)

if __name__ == '__main__': unittest.main()
