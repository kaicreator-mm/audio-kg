import unittest,json,copy
import numpy as np
import vocal_timbre as v
import vocal_timbre_index as ix
import workflows as w

class VocalTimbreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.r=v.run();cls.c=cls.r['cases']
    def test_replay(self):self.assertEqual(self.r,json.loads((v.HERE/'VOCAL-TIMBRE-RESULTS.json').read_text()))
    def test_improvement(self):
        for c in self.c[:3]:
            for n in c['notes']:
                self.assertEqual(n['selected'],'compensated');self.assertGreater(n['prior_rmse'],.007);self.assertLess(n['output_rmse'],1e-7);self.assertLess(n['output_target_shape_db'],1e-5)
    def test_wrong_model(self):
        for n in self.c[3]['notes']:self.assertEqual(n['reason'],'MODEL_MISMATCH');self.assertFalse(n['compensation_attempted']);self.assertEqual(n['output'],n['pitch'])
    def test_noise_and_independent_note(self):self.assertEqual([n['selected'] for n in self.c[4]['notes']],['unchanged','compensated'])
    def test_cap(self):
        for n in self.c[5]['notes']:self.assertEqual(n['reason'],'GAIN_CAP');self.assertFalse(n['compensation_attempted'])
    def test_support(self):
        for c in self.c:
            self.assertTrue(c['exterior_exact']);self.assertLess(c['grid16'],.95)
            for n in c['notes']:
                if n['selected']=='compensated':self.assertTrue(n['compensation_exterior_exact']);self.assertLess(n['edge_edit_derivative'],.004)
    def test_independent_rhs(self):
        x,_,notes=v.fixture(0);a,b,f,*_=notes[0];wins=[x[a+960:a+5760],x[b-5760:b-960]]
        for (amp,r),(other,z) in zip(v.paired_profiles(wins,f),[v.profile(y,f) for y in wins]):np.testing.assert_allclose(amp,other,rtol=0,atol=1e-12);self.assertAlmostEqual(r,z,places=12)
    def test_initial_output_unchanged(self):self.assertEqual([c['output'] for c in self.c],[c['output'] for c in json.loads((v.HERE/'VOCAL-TIMBRE-INITIAL.json').read_text())['cases']])
    def test_invalid(self):
        x,_,notes=v.fixture(0);a,b,src,dst,ar,exc,cap=notes[0];lab=v.Lab()
        for args in [(a,b,True,dst,ar,exc,cap),(a,b,src,dst,[1,2],exc,cap),(a,b,src,dst,ar,[0]*6,cap),(a,a+100,src,dst,ar,exc,cap)]:
            with self.assertRaises(ValueError):v.render(lab,'bad',x,*args)
        self.assertEqual(lab.rows,[])
    def test_receipts(self):self.assertEqual(len(self.r['calls']),19);self.assertEqual(sum(c['candidate']==v.TIMBRE for c in self.r['calls']),7)
    def test_experience(self):self.assertEqual(len(ix.query('pitch-envelope')['measurements']),6);self.assertLess(ix.query('shared-profile')['measurements']['max_amplitude_delta'],1e-12)
    def test_tamper(self):
        r=copy.deepcopy(self.r);r['cases'][0]['notes'][0]['pitch']['sha256']='bad'
        with self.assertRaises(ValueError):ix.build(r)
        r=copy.deepcopy(self.r);r['source_sha256']='bad'
        with self.assertRaises(ValueError):ix.build(r)
if __name__=='__main__':unittest.main()
