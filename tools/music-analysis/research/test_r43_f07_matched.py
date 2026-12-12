import unittest
from unittest.mock import patch
import numpy as np
import r43_f07_matched as m


class Matched(unittest.TestCase):
    def setUp(self):
        t=np.arange(24000)/48000
        # Separate aligned stationary harmonic controls, not natural truth.
        self.x=sum(.055/(k**.45)*np.cos(2*np.pi*220*k*t) for k in range(1,24)).astype('<f4')
        self.r=sum(.044/(k**.3)*np.cos(2*np.pi*220*k*t+.3) for k in range(1,24)).astype('<f4')
        self.s=(2400,21600)

    def test_actual_pair(self):
        for cents in (-50,50):
            x,r=self.x.copy(),self.r.copy()
            with patch.object(m,'degrade',wraps=m.degrade) as d, patch.object(m.f07,'run',wraps=m.f07.run) as run:
                y,q=m.run(x,r,cents,self.s,authority_ref='analytic',authorize=lambda _:True)
                self.assertEqual(d.call_count,1)
                self.assertEqual(run.call_count,3)
                args=[c.args for c in run.call_args_list]
                self.assertTrue(all(a[0] is args[0][0] and a[1] is args[0][1] for a in args))
                self.assertFalse(args[0][0].flags.writeable)
                self.assertFalse(args[0][1].flags.writeable)
                self.assertNotEqual(m.sha(args[0][0]),m.sha(x))
                self.assertEqual(m.sha(args[0][1]),m.sha(r))
            self.assertEqual(q['degradation']['state'],'RENDERED')
            self.assertEqual(q['arms']['BYPASS']['state'],'IDENTITY')
            self.assertEqual(set(y),set(m.ROUTES))
            self.assertEqual(q['arms']['EXACT_X41']['state'],'RENDERED')
            for route in m.ROUTES:
                a=q['arms'][route]
                self.assertIn(a['state'],('IDENTITY','RENDERED','ABSTAIN','NO_CHANGE'))
                self.assertEqual(a['input_sha256'],q['degraded_sha256'])
                self.assertEqual(a['output_sha256'],m.sha(y[route]))
                self.assertEqual(y[route][:2400].tobytes(),y['BYPASS'][:2400].tobytes())
                self.assertEqual(y[route][21600:].tobytes(),y['BYPASS'][21600:].tobytes())
            np.testing.assert_array_equal(x,self.x);np.testing.assert_array_equal(r,self.r)
            print('ACTUAL',cents,{k:v['state'] for k,v in q['arms'].items()})

    def test_refuse_before_degrade(self):
        with patch.object(m,'degrade') as d:
            for auth in (None,lambda _:False,lambda _:1):
                with self.assertRaises(ValueError):m.run(self.x,self.r,50,self.s,authority_ref='a',authorize=auth)
            with self.assertRaises(ValueError):m.run(self.x,self.x,50,self.s,authority_ref='a',authorize=lambda _:True)
            d.assert_not_called()

    def test_failed_degradation_and_arm(self):
        with patch.object(m,'degrade',side_effect=ValueError('witness')),patch.object(m.f07,'run') as f:
            y,q=m.run(self.x,self.r,50,self.s,authority_ref='a',authorize=lambda _:True)
            self.assertEqual(q['degradation_failure'],'witness'); f.assert_not_called()
            self.assertTrue(all(v is None for v in y.values()))
            self.assertTrue(all(v['state']=='NOT_RUN' for v in q['arms'].values()))
        with patch.object(m.f07,'run',side_effect=ValueError('arm failed')):
            y,q=m.run(self.x,self.r,0,self.s,authority_ref='a',authorize=lambda _:True)
            self.assertEqual(q['arms']['BYPASS']['state'],'IDENTITY')
            self.assertTrue(all(q['arms'][r]['state']=='FAIL' and y[r] is None for r in m.ROUTES[1:]))
            self.assertEqual(y['BYPASS'].tobytes(),self.x.tobytes())

if __name__=='__main__': unittest.main()
