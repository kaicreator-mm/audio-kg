import copy
import unittest
from r5_route_manifest import ROUTES, build_manifest, seal

S='a'*64
G=dict(rate=44100,frames=88200,channels=2)

def fixture(peak=.7,gain=-1.7,ceiling=-1.,budget=3.,nodes=True):
    a=dict(schema='r5-b01-v1',source_pcm_sha256=S,clock_id='clock',geometry=G,peak_measurement=dict(pcm_sha256=S,conservative_peak_db=peak,**G))
    node=dict(id='scalar-baseline',capability='MIX_LINKED_SCALAR_GAIN',support=[0,88200],halo=[0,88200],parameters=dict(proposed_gain_db=gain,max_abs_gain_db=budget,ceiling_db=ceiling),depends_on=[],state='PROPOSAL_ONLY_HOLD')
    p=dict(schema='r5-c01-symbolic-v1',source_pcm_sha256=S,clock_id='clock',geometry=G,acoustic_pin=seal(a),decision='HOLD' if nodes else 'NO_CHANGE',nodes=[node] if nodes else [],held=[],execution_authority=False,edit_eligible=False)
    p['proposal_id']=seal(p)
    return p,a

def reseal(p):
    p.pop('proposal_id');p['proposal_id']=seal(p)

class Tests(unittest.TestCase):
    def test_replan(self):
        p,a=fixture(); r=build_manifest(p,a);self.assertEqual(r['rows'][0]['reason'],'REPLAN_PARAMETER_DRIFT');self.assertAlmostEqual(r['rows'][0]['adapter_parameters']['required_gain_db'],-1.9)
    def test_bound_but_unqualified(self):
        r=build_manifest(*fixture(gain=-1.9)); self.assertEqual(r['rows'][0]['reason'],'ACTUAL_ROUTE_QUALIFICATION_REQUIRED');self.assertFalse(r['actual_edit_eligible']);self.assertFalse(r['execution_authority'])
    def test_budget(self): self.assertEqual(build_manifest(*fixture(peak=2.,gain=-3.))['rows'][0]['reason'],'ADAPTER_GAIN_CAP')
    def test_no_change(self): self.assertEqual(build_manifest(*fixture(peak=-2.,nodes=False))['state'],'NO_CHANGE')
    def test_changed_evidence(self):
        p,a=fixture();a['clock_id']='other';self.assertRaisesRegex(ValueError,'ACOUSTIC_PIN',build_manifest,p,a)
    def test_changed_proposal(self):
        p,a=fixture();p['nodes'][0]['parameters']['proposed_gain_db']=-2.;self.assertRaisesRegex(ValueError,'PROPOSAL_PIN',build_manifest,p,a)
    def test_authority(self):
        p,a=fixture();p['execution_authority']=True;reseal(p);self.assertRaisesRegex(ValueError,'PROPOSAL_ONLY',build_manifest,p,a)
    def test_support(self):
        p,a=fixture();p['nodes'][0]['halo']=[0,1];reseal(p);self.assertRaisesRegex(ValueError,'SCALAR_FOOTPRINT',build_manifest,p,a)
    def test_unknown_route(self):
        p,a=fixture();p['nodes'][0]['capability']='VOCAL_VIBRATO';reseal(p);self.assertEqual(build_manifest(p,a)['rows'][0]['reason'],'NO_PINNED_ADAPTER')
    def test_families(self):
        self.assertEqual(len(ROUTES),12);self.assertEqual({x[0] for x in ROUTES.values()},{'Melodyne','RX','Nectar','Ozone'})
    def test_immutable(self):
        p,a=fixture();q,b=copy.deepcopy(p),copy.deepcopy(a);self.assertEqual(build_manifest(p,a),build_manifest(q,b));self.assertEqual((p,a),(q,b))
if __name__=='__main__': unittest.main()
