import copy
import unittest
from r5_recipe_join import seal, join_draft


def fixture(specs):
    common=dict(source_pcm_sha256='a'*64,clock_id='native',geometry=dict(frames=44100,rate=44100,channels=2))
    nodes=[];rows=[]
    for cid, halo, deps in specs:
        n=dict(id=cid,capability='MIX_TEST',support=halo,halo=halo,parameters={},depends_on=deps,state='PROPOSAL_ONLY_HOLD')
        nodes.append(n)
        rows.append(dict(node_id=cid,capability=n['capability'],support=halo,halo=halo,parameters={},state='HOLD',reason='UNQUALIFIED',actual_edit_eligible=False,execution_authority=False,**common))
    p=dict(schema='r5-c01-symbolic-v1',nodes=nodes,decision='HOLD' if nodes else 'NO_CHANGE',execution_authority=False,edit_eligible=False,**common)
    p['proposal_id']=seal(p)
    m=dict(schema='r5-c02-manifest-draft-v1',proposal_id=p['proposal_id'],rows=rows,state=p['decision'],execution_authority=False,actual_edit_eligible=False,**common)
    m['manifest_id']=seal(m)
    return p,m


def reseal(x,k):
    x.pop(k);x[k]=seal(x)


class Tests(unittest.TestCase):
    def test_no_change(self): self.assertEqual(join_draft(*fixture([]))['state'],'NO_CHANGE')
    def test_disjoint(self):
        j=join_draft(*fixture([('a',[0,10],[]),('b',[20,30],[])]));self.assertEqual(j['planned_native_footprint'],[[0,10],[20,30]]);self.assertFalse(j['execution_authority'])
    def test_overlap(self): self.assertRaisesRegex(ValueError,'UNSERIALIZED_OVERLAP',join_draft,*fixture([('a',[0,20],[]),('b',[10,30],[])]))
    def test_transitive(self):
        j=join_draft(*fixture([('a',[0,20],[]),('b',[10,30],['a']),('c',[5,40],['b'])]));self.assertEqual(j['planned_native_footprint'],[[0,40]]);self.assertTrue(j['schedule'][2]['requires_fresh_intermediate_observation'])
    def test_future(self): self.assertRaisesRegex(ValueError,'STAGE_BINDING',join_draft,*fixture([('a',[0,20],['b']),('b',[20,30],[])]))
    def test_stale(self):
        p,m=fixture([('a',[0,20],[])]);m['rows'][0]['reason']='changed';self.assertRaisesRegex(ValueError,'STALE_MANIFEST_ID',join_draft,p,m)
    def test_parameter_drift(self):
        p,m=fixture([('a',[0,20],[])]);m['rows'][0]['parameters']={'gain':-1};reseal(m,'manifest_id');self.assertRaisesRegex(ValueError,'STAGE_BINDING',join_draft,p,m)
    def test_false_authority(self):
        p,m=fixture([('a',[0,20],[])]);m['rows'][0]['actual_edit_eligible']=True;reseal(m,'manifest_id');self.assertRaisesRegex(ValueError,'STAGE_BINDING',join_draft,p,m)
    def test_stage_cap(self): self.assertRaisesRegex(ValueError,'STAGE_COUNT',join_draft,*fixture([(str(i),[i*10,i*10+10],[]) for i in range(5)]))
    def test_determinism(self):
        p,m=fixture([('a',[0,20],[])]);q,r=copy.deepcopy((p,m));self.assertEqual(join_draft(p,m),join_draft(q,r));self.assertEqual((p,m),(q,r))
