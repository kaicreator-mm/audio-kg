import copy
import unittest
import numpy as np
from r5_native_output_guard import compare_native, pcm_pin, seal


class GuardTests(unittest.TestCase):
    def setUp(self):
        self.x = np.zeros((44100, 2), dtype='<f4')
        self.x[:, 0] = .25
        self.y = self.x.copy()
        self.y[200:300] *= .8
        self.g = dict(rate=44100, frames=len(self.x), channels=2)
        self.j = dict(schema='r5-joined-draft-v1', state='HOLD', geometry=self.g,
                      source_pcm_sha256=pcm_pin(self.x), clock_id='fixture-clock',
                      planned_native_footprint=[[100,400]], execution_authority=False, edit_eligible=False)
        self.reseal()

    def reseal(self):
        self.j.pop('join_id', None)
        self.j['join_id'] = seal(self.j)

    def check(self, **kw):
        args = dict(joined=self.j, expected_candidate_sha256=pcm_pin(self.y),
                    clock_map=dict(kind='IDENTITY_NATIVE', origin_clock_id='fixture-clock',
                                   origin_pcm_sha256=pcm_pin(self.x), output_pcm_sha256=pcm_pin(self.y), geometry=self.g),
                    editable=[[100,400]], protected=[[0,100]], unknown=[[400,len(self.x)]])
        args.update(kw)
        return compare_native(self.x, self.y, **args)

    def test_local(self):
        r=self.check(); self.assertEqual(r['state'],'CONSISTENT_UNQUALIFIED'); self.assertEqual(r['changed_frames'],100); self.assertFalse(r['edit_eligible']); self.assertFalse(r['execution_authority'])
    def test_outside(self):
        self.y[401,0]=.2; self.assertEqual(self.check()['reason'],'OUTSIDE_FOOTPRINT_CHANGED')
    def test_signed_zero(self):
        self.y[0,1]=-0.; self.assertEqual(self.check()['reason'],'OUTSIDE_FOOTPRINT_CHANGED')
    def test_protected_halo(self):
        self.assertEqual(self.check(protected=[[100,101]])['reason'],'PROTECTED_OR_UNKNOWN_INFLUENCE')
    def test_unknown_halo(self):
        self.assertEqual(self.check(unknown=[[399,400]])['reason'],'PROTECTED_OR_UNKNOWN_INFLUENCE')
    def test_uneditable(self):
        self.assertEqual(self.check(editable=[[200,300]])['reason'],'FOOTPRINT_NOT_EDITABLE')
    def test_stale(self):
        self.j['clock_id']='other'; self.assertEqual(self.check()['reason'],'DRAFT_BINDING')
    def test_bad_output_pin(self):
        self.assertEqual(self.check(expected_candidate_sha256='0'*64)['reason'],'PCM_PIN')
    def test_no_clock_map(self):
        self.assertEqual(self.check(clock_map={'kind':'RESAMPLE'})['reason'],'CLOCK_MAP_UNSUPPORTED')
    def test_nonfinite(self):
        self.y[250,0]=np.nan; self.assertEqual(self.check()['reason'],'PCM_GEOMETRY_OR_RANGE')
    def test_no_change(self):
        self.j['state']='NO_CHANGE'; self.j['planned_native_footprint']=[]; self.reseal(); self.y=self.x.copy(); self.assertEqual(self.check()['changed_frames'],0)
        self.y[250,0]=.1; self.assertEqual(self.check()['reason'],'OUTSIDE_FOOTPRINT_CHANGED')
    def test_multiple_footprints(self):
        self.j['planned_native_footprint']=[[100,400],[500,600]]; self.reseal(); self.y[510:520,0]=.1
        self.assertEqual(self.check(editable=[[100,400],[500,600]],unknown=[[400,500],[600,len(self.x)]])['changed_frames'],110)
        self.y[450,0]=.1; self.assertEqual(self.check(editable=[[100,400],[500,600]],unknown=[[400,500],[600,len(self.x)]])['reason'],'OUTSIDE_FOOTPRINT_CHANGED')
    def test_immutable(self):
        x,y,j=self.x.copy(),self.y.copy(),copy.deepcopy(self.j)
        self.assertEqual(self.check(),self.check()); np.testing.assert_array_equal(self.x,x); np.testing.assert_array_equal(self.y,y); self.assertEqual(self.j,j)

if __name__=='__main__': unittest.main()
