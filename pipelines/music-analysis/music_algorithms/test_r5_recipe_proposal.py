import copy, unittest
from r5_recipe_proposal import propose,seal
S='a'*64; C='clock'; G=dict(rate=44100,frames=88200,channels=2)
def event(family='transient',support=[100,200],src=S,clock=C):
    e=dict(family=family,support=support,halo=support,source_pcm_sha256=src,clock_id=clock,status='OBSERVED',intent='UNKNOWN',protection='UNKNOWN');e['id']=seal(e);return e
def acoustic(value=-2,events=()):
    return dict(schema='r5-b01-v1',source_pcm_sha256=S,clock_id=C,geometry=G,events=list(events),peak_measurement=dict(pcm_sha256=S,conservative_peak_db=value,**G) if value is not None else None)
def vocal(events=()):
    digest='b'*64; cid='child';obs=dict(geometry=G,source_pcm_sha256=digest,clock_id=cid,events=list(events))
    return dict(schema='r5-b02-song-packet-v1',source_pcm_sha256=S,clock_id=C,geometry=G,state='OBSERVATION',chunks=[dict(native_support=[0,G['frames']],local_to_native_offset=0,child_pcm_sha256=digest,child_clock_id=cid,observation=obs)])
class Tests(unittest.TestCase):
    def test_compliant(self): self.assertEqual(propose(acoustic(),vocal())['decision'],'NO_CHANGE')
    def test_peak(self):
        p=propose(acoustic(.7,[event('true_peak',[0,G['frames']])]),vocal());self.assertEqual(p['decision'],'HOLD');self.assertAlmostEqual(p['nodes'][0]['parameters']['proposed_gain_db'],-1.9);self.assertFalse(p['execution_authority']);self.assertFalse(p['edit_eligible'])
    def test_missing(self): self.assertEqual(propose(acoustic(None))['decision'],'HOLD')
    def test_cap(self): self.assertEqual(propose(acoustic(3),vocal())['nodes'],[])
    def test_context(self):
        p=propose(acoustic(-2,[event()]),vocal([event('pitch',src='b'*64,clock='child')]));self.assertFalse(p['nodes']);self.assertEqual({h['capability'] for h in p['held']},{'LOCAL_REPAIR','VOCAL_PITCH'})
    def test_stale(self):
        a=acoustic(-2,[event()]);a['events'][0]['support']=[101,200];self.assertRaises(ValueError,propose,a)
    def test_chunk_gap(self):
        v=vocal();v['chunks'][0]['native_support']=[1,G['frames']];self.assertRaises(ValueError,propose,acoustic(),v)
    def test_deterministic(self):
        a=acoustic(.2,[event('true_peak',[0,G['frames']])]);b=copy.deepcopy(a);self.assertEqual(propose(a,vocal()),propose(b,vocal()));self.assertEqual(a,b)
if __name__=='__main__': unittest.main()
