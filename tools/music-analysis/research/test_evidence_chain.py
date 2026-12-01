import unittest
from evidence_chain import algorithm_output,observe,verify,conflict,interpret,generalize,admit,contradict,LEVELS,STATES,digest
from paired_contracts import candidate_task
H=lambda c:c*64
def task(content):
    content=H(content)
    b={'content_sha':content,'plan':H('a'),'context_identity':H('b'),'stage_identity':H('c'),'payload_sha256':H('d'),'profile_sha256':H('e')}
    m={'stage':'acoustic','acceptedClaims':0,'reference_verified':False,'execution_authorized_by_knowledge':False,'route':'RUN_BOUNDED_CANDIDATE','knowledge_basis':['K07-CL-AC05@1'],'reference_needed':'calibrated measurement'}
    return candidate_task(b,m)
def ref(content='1',**kw):
    content=H(content)
    r={'kind':'CALIBRATED_MEASUREMENT','receipt_sha256':H('f'),'source':'independent fixture X','content_sha':content,'interval_ms':[0,20000],'independent_of_predictions':True,'derived_from_model':False,'applicability':'APPLICABLE'};return r|kw
class T(unittest.TestCase):
    def test_levels_not_skipped(self):
        ao=algorithm_output(observe(task('1'))['binding'],'acoustic',H('9'))
        self.assertEqual(ao['level'],'ALGORITHM_OUTPUT');self.assertEqual(ao['authority'],'NOT_ADMITTED')
        with self.assertRaises(ValueError):verify(ao,ref())                       # raw output cannot be verified
        ob=observe(task('1'))
        with self.assertRaises(ValueError):interpret([ob],'statement')            # observation is not an event
        ev=verify(ob,ref());self.assertEqual((ev['level'],ev['state']),('VERIFIED_EVENT','SUPPORTED'))
        with self.assertRaises(ValueError):generalize([ev],{'languages':['my'],'musical_context':'x','evidence_count':1})   # event is not an interpretation
    def test_model_derived_reference_rejected(self):
        ob=observe(task('1'))
        for bad in ({'derived_from_model':True},{'independent_of_predictions':False},{'content_sha':'2'},{'applicability':'MAYBE'},{'interval_ms':[5,5]}):
            with self.subTest(bad=bad),self.assertRaises(ValueError):verify(ob,ref()|bad)
    def test_reference_states(self):
        ob=observe(task('1'))
        self.assertEqual(verify(ob,ref(applicability='NOT_APPLICABLE'))['state'],'NOT_APPLICABLE')
        self.assertEqual(verify(ob,ref(applicability='UNCERTAIN'))['state'],'UNKNOWN')
    def test_single_song_interpretation_bounds(self):
        e1=verify(observe(task('1')),ref());e2=verify(observe(task('2')),ref('2'))
        with self.assertRaises(ValueError):interpret([e1,e2],'mixes songs')
        i=interpret([e1],'statement');self.assertEqual((i['level'],i['state'],i['scope']['kind']),('SONG_INTERPRETATION','SUPPORTED','SINGLE_SONG'))
        self.assertEqual(i['authority'],'NOT_ADMITTED');self.assertEqual(i['acceptedClaims'],0)
    def test_conflict_visible_not_resolved(self):
        a=observe(task('1'))|{'binding':observe(task('1'))['binding']|{'stage_identity':H('c')}}
        e1=verify(observe(task('1')),ref());e2=verify(observe(task('1'))|{'binding':observe(task('1'))['binding']|{'stage_identity':H('7')}},ref(receipt_sha256=H('8')))
        c=conflict(e1,e2);self.assertEqual(c['state'],'CONFLICTING');self.assertIsNone(c['adjudication'])
        i=interpret([c],'s');self.assertEqual(i['state'],'CONFLICTING')
    def test_cross_song_needs_distinct_songs_and_scope(self):
        def song(c):
            return interpret([verify(observe(task(c)),ref(c))],'statement')
        with self.assertRaises(ValueError):generalize([song('1'),song('1'),song('1')],{'languages':['my'],'musical_context':'x','evidence_count':3})
        with self.assertRaises(ValueError):generalize([song('1'),song('2'),song('3')],{'languages':['my'],'musical_context':'x','evidence_count':2})
        g=generalize([song('1'),song('2'),song('3')],{'languages':['my'],'musical_context':'x','evidence_count':3});self.assertEqual((g['level'],g['state']),('CROSS_SONG_REGULARITY','SUPPORTED'));self.assertEqual(g['authority'],'NOT_ADMITTED')
    def test_counterexample_blocks(self):
        def song(c,state='SUPPORTED'):
            e=verify(observe(task(c)),ref(c))
            return interpret([e],'statement')
        ce=interpret([contradict(verify(observe(task('4')),ref('4')),'statement')],'statement')
        g=generalize([song('1'),song('2'),song('3')],{'languages':['my'],'musical_context':'x','evidence_count':3},[ce]);self.assertEqual(g['state'],'COUNTEREXAMPLE')
        with self.assertRaises(ValueError):admit(g,{'gate':'INDEPENDENT','review_receipt_sha256':H('d'),'accepted_claims':1})
        g2=generalize([song('1'),song('2'),song('3')],{'languages':['my'],'musical_context':'x','evidence_count':3})
        with self.assertRaises(ValueError):admit(song('1'),{'gate':'INDEPENDENT','review_receipt_sha256':H('d'),'accepted_claims':1})   # single song can never be admitted
        with self.assertRaises(ValueError):admit(g2,{'gate':'SELF','review_receipt_sha256':H('d'),'accepted_claims':1})
        with self.assertRaises(ValueError):admit(g2,{'gate':'INDEPENDENT','review_receipt_sha256':H('d'),'accepted_claims':1})   # original unchanged
    def test_member_counterexample_unknown(self):
        a=interpret([verify(observe(task('1')),ref())],'statement')
        b=interpret([contradict(verify(observe(task('2')),ref('2')),'statement')],'statement')
        c=interpret([verify(observe(task('3')),ref('3',applicability='UNCERTAIN'))],'statement')
        scope={'languages':['my'],'musical_context':'x','evidence_count':1}
        g=generalize([a,b,c],scope)
        self.assertEqual(g['state'],'COUNTEREXAMPLE')
        self.assertEqual(g['supporting_songs'],[H('1')])
        self.assertIn(digest(b),g['counterexamples'])
        self.assertIn(digest(c),g['unresolved'])
        with self.assertRaises(ValueError):generalize([a,b,c],scope|{'evidence_count':3})
        self.assertEqual(generalize([a],scope)['state'],'UNKNOWN')
        with self.assertRaises(ValueError):generalize([a,interpret([verify(observe(task('2')),ref('2'))],'other')],scope|{'evidence_count':2})
    def test_binding_tamper_rejected(self):
        t=task('1');t['content_sha']='zz'
        with self.assertRaises(ValueError):observe(t)
        self.assertEqual(LEVELS,('ALGORITHM_OUTPUT','CANDIDATE_OBSERVATION','VERIFIED_EVENT','SONG_INTERPRETATION','CROSS_SONG_REGULARITY'));self.assertEqual(STATES,('SUPPORTED','CONFLICTING','COUNTEREXAMPLE','UNKNOWN','NOT_APPLICABLE'))
if __name__=='__main__':unittest.main()
