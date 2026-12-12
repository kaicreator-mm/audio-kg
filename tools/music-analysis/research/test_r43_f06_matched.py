import unittest
from unittest.mock import patch
import numpy as np
import r43_f06_matched as m


def fixture():
    centers = (60, 62, 64, 65, 67, 69, 71, 63.45)
    x = np.zeros(43200*len(centers), dtype='<f4')
    s = []
    t = np.arange(38400)/48000
    env = np.ones(len(t)); env[:960] = np.linspace(0, 1, 960); env[-960:] = env[:960][::-1]
    for j, c in enumerate(centers):
        a = j*43200; b = a+38400
        x[a:b] = (.25*env*np.cos(2*np.pi*m.f06.hz(c)*t)).astype('<f4')
        s.append([a,b])
    return x,s


def invoke(x,s):
    q = m.binding(x,s,'fixture-only')
    return m.run(x,s,authority_ref='fixture-only',authorize=lambda a:a==q)


class Matched(unittest.TestCase):
    def test_actual_shared_render(self):
        x,s=fixture(); before=x.copy()
        with patch.object(m.f06,'observe',wraps=m.f06.observe) as observe, patch.object(m.f06,'correct_center',wraps=m.f06.correct_center) as render:
            y,r=invoke(x,s)
            self.assertEqual(observe.call_count,len(s))
            self.assertGreaterEqual(render.call_count,2)
        self.assertEqual(set(y),set(m.ROUTES))
        self.assertEqual(len({a['observation_sha256'] for a in r['arms'].values()}),1)
        self.assertEqual(r['arms']['NEAREST']['notes'][-1]['target_midi'],63)
        self.assertEqual(r['arms']['KEY']['notes'][-1]['target_midi'],64)
        for route in ('NEAREST','KEY'):
            self.assertEqual(r['arms'][route]['notes'][-1]['state'],'RENDERED')
        self.assertTrue(np.array_equal(x,before)); self.assertTrue(np.array_equal(y['BYPASS'],x))
        a,b=s[-1]
        for v in y.values():
            self.assertEqual(v.shape,x.shape); self.assertTrue(np.array_equal(v[:a],x[:a])); self.assertTrue(np.array_equal(v[b:],x[b:]))
        self.assertFalse(np.array_equal(y['KEY'],y['NEAREST']))
        print('MATCHED',[(k,v['notes'][-1]['state'],v['notes'][-1]['target_midi']) for k,v in r['arms'].items()],flush=True)
        self.assertEqual(r['actual_dev_pairs'],0)
    def test_authority_and_scope(self):
        x,s=fixture()
        with patch.object(m.f06,'observe',wraps=m.f06.observe) as observe:
            for authorize in (None,lambda _:False,lambda _:1):
                with self.assertRaises(ValueError):m.run(x,s,authority_ref='fixture-only',authorize=authorize)
            self.assertEqual(observe.call_count,0)
        with self.assertRaises(ValueError):invoke(x,[[0,18000]])
    def test_renderer_failure_retained(self):
        x,s=fixture()
        with patch.object(m.f06,'correct_center',side_effect=ValueError('forced failure')):
            y,r=invoke(x,s)
        for route in ('NEAREST','KEY'):
            self.assertEqual(r['arms'][route]['state'],'FAIL')
            self.assertEqual(r['arms'][route]['notes'][-1]['state'],'FAIL_RENDER')
            self.assertTrue(np.array_equal(y[route],x))

if __name__=='__main__':unittest.main(verbosity=2)
