import unittest
from evidence_chain import algorithm_output,observe,verify,conflict,interpret,generalize,admit,contradict,LEVELS,STATES,digest
from paired_contracts import candidate_task
H=lambda c:c*64

def task(content):
    content=H(content)
    b={'content_sha':content,'plan':H('a'),'context_identity':H('b'),'stage_identity':H('c'),'payload_sha256':H('d'),'profile_sha256':H('e')}
    m={'stage':'acoustic','acceptedClaims':0,'reference_verified':False,'execution_authorized_by_knowledge':False,'route':'RUN_BOUNDED_CANDIDATE','knowledge_basis':['K07-CL-AC05@1'],'reference_needed':'calibrated measurement'}
    return candidate_task(b,m)

def scope(content='1',interval=(900000,920000),**kw):
    unit={'1':'7','2':'8','3':'9','4':'0'}[content]
    clip={'1':'a','2':'b','3':'c','4':'d'}[content]
    s={'kind':'BLIND_CLIP_INTERVAL','unit':H(unit),'content_sha':H(content),'clip_sha256':H(clip),'manifest_sha256':H('e'),'mapping_sha256':H('f'),'interval_ms':list(interval)}
    return s|kw

def ref(content='1',**kw):
    s=scope(content)
    r={'kind':'CALIBRATED_MEASUREMENT','receipt_sha256':H('f'),'source':'independent fixture X','content_sha':s['content_sha'],'unit':s['unit'],'clip_sha256':s['clip_sha256'],'manifest_sha256':s['manifest_sha256'],'mapping_sha256':s['mapping_sha256'],'interval_ms':s['interval_ms'],'independent_of_predictions':True,'derived_from_model':False,'applicability':'APPLICABLE'}
    return r|kw

def event(content='1',**reference_changes):
    return verify(observe(task(content),scope(content)),ref(content,**reference_changes))

class T(unittest.TestCase):
    def test_levels_not_skipped(self):
        ob=observe(task('1'),scope('1'))
        ao=algorithm_output(ob['binding'],'acoustic',H('d'))
        self.assertEqual(ao['level'],'ALGORITHM_OUTPUT')
        self.assertEqual(ao['authority'],'NOT_ADMITTED')
        with self.assertRaises(ValueError):verify(ao,ref())
        with self.assertRaises(ValueError):interpret([ob],'statement')
        ev=verify(ob,ref())
        self.assertEqual((ev['level'],ev['state']),('VERIFIED_EVENT','SUPPORTED'))
        with self.assertRaises(ValueError):generalize([ev],{'languages':['my'],'musical_context':'x','evidence_count':1})

    def test_model_derived_reference_rejected(self):
        ob=observe(task('1'),scope('1'))
        for bad in ({'derived_from_model':True},{'independent_of_predictions':False},{'content_sha':'2'},{'applicability':'MAYBE'},{'interval_ms':[900000,919999]}):
            with self.subTest(bad=bad),self.assertRaises(ValueError):verify(ob,ref()|bad)

    def test_reference_scope_must_match_exact_unit_and_interval(self):
        ob=observe(task('1'),scope('1'))
        self.assertEqual(verify(ob,ref())['scope']['interval_ms'],[900000,920000])
        bad=[
            {'interval_ms':[0,20000]},
            {'unit':H('8')},
            {'clip_sha256':H('b')},
            {'manifest_sha256':H('z')},
            {'mapping_sha256':H('z')},
        ]
        for change in bad:
            with self.subTest(change=change),self.assertRaises(ValueError):verify(ob,ref()|change)

    def test_observation_requires_frozen_scope(self):
        with self.assertRaises(TypeError):observe(task('1'))
        with self.assertRaises(ValueError):observe(task('1'),scope('2'))
        with self.assertRaises(ValueError):observe(task('1'),scope('1',interval=(900000,919999)))
        with self.assertRaises(ValueError):observe(task('1'),scope('1')|{'unexpected':'field'})

    def test_reference_states(self):
        ob=observe(task('1'),scope('1'))
        self.assertEqual(verify(ob,ref(applicability='NOT_APPLICABLE'))['state'],'NOT_APPLICABLE')
        self.assertEqual(verify(ob,ref(applicability='UNCERTAIN'))['state'],'UNKNOWN')

    def test_single_song_interpretation_bounds(self):
        e1=event('1');e2=event('2')
        with self.assertRaises(ValueError):interpret([e1,e2],'mixes songs')
        i=interpret([e1],'statement')
        self.assertEqual((i['level'],i['state'],i['scope']['kind']),('SONG_INTERPRETATION','SUPPORTED','SINGLE_SONG'))
        self.assertEqual(i['authority'],'NOT_ADMITTED')
        self.assertEqual(i['acceptedClaims'],0)

    def test_conflict_visible_not_resolved(self):
        e1=event('1')
        e2=event('1',receipt_sha256=H('8'))
        c=conflict(e1,e2)
        self.assertEqual(c['state'],'CONFLICTING')
        self.assertIsNone(c['adjudication'])
        i=interpret([c],'s')
        self.assertEqual(i['state'],'CONFLICTING')

    def test_cross_song_needs_distinct_songs_and_scope(self):
        def song(c):return interpret([event(c)],'statement')
        with self.assertRaises(ValueError):generalize([song('1'),song('1'),song('1')],{'languages':['my'],'musical_context':'x','evidence_count':3})
        with self.assertRaises(ValueError):generalize([song('1'),song('2'),song('3')],{'languages':['my'],'musical_context':'x','evidence_count':2})
        g=generalize([song('1'),song('2'),song('3')],{'languages':['my'],'musical_context':'x','evidence_count':3})
        self.assertEqual((g['level'],g['state']),('CROSS_SONG_REGULARITY','SUPPORTED'))
        self.assertEqual(g['authority'],'NOT_ADMITTED')

    def test_generalization_threshold_is_persisted(self):
        def song(c):return interpret([event(c)],'same proposition')
        g=generalize([song('1'),song('2')],{'languages':['my'],'musical_context':'x','evidence_count':2},min_songs=2)
        self.assertEqual(g['state'],'SUPPORTED')
        self.assertEqual(g['required_songs'],2)
        self.assertEqual(g['supporting_song_count'],2)
        self.assertFalse(g['underpowered'])
        g2=generalize([song('1'),song('2')],{'languages':['my'],'musical_context':'x','evidence_count':2})
        self.assertEqual(g2['state'],'UNKNOWN')
        self.assertEqual(g2['required_songs'],3)
        self.assertTrue(g2['underpowered'])

    def test_counterexample_blocks_and_research_admission_disabled(self):
        ce=interpret([contradict(event('4'),'statement')],'statement')
        g=generalize([interpret([event('1')],'statement'),interpret([event('2')],'statement'),interpret([event('3')],'statement')],{'languages':['my'],'musical_context':'x','evidence_count':3},[ce])
        self.assertEqual(g['state'],'COUNTEREXAMPLE')
        with self.assertRaises(ValueError):admit(g,{'gate':'INDEPENDENT','review_receipt_sha256':H('d'),'accepted_claims':1})
        g2=generalize([interpret([event('1')],'statement'),interpret([event('2')],'statement'),interpret([event('3')],'statement')],{'languages':['my'],'musical_context':'x','evidence_count':3})
        with self.assertRaises(ValueError):admit(interpret([event('1')],'statement'),{'gate':'INDEPENDENT','review_receipt_sha256':H('d'),'accepted_claims':1})
        with self.assertRaises(ValueError):admit(g2,{'gate':'SELF','review_receipt_sha256':H('d'),'accepted_claims':1})
        with self.assertRaises(ValueError):admit(g2,{'gate':'INDEPENDENT','review_receipt_sha256':H('d'),'accepted_claims':1})

    def test_member_counterexample_unknown(self):
        a=interpret([event('1')],'statement')
        b=interpret([contradict(event('2'),'statement')],'statement')
        c=interpret([verify(observe(task('3'),scope('3')),ref('3',applicability='UNCERTAIN'))],'statement')
        s={'languages':['my'],'musical_context':'x','evidence_count':1}
        g=generalize([a,b,c],s)
        self.assertEqual(g['state'],'COUNTEREXAMPLE')
        self.assertEqual(g['supporting_songs'],[H('1')])
        self.assertIn(digest(b),g['counterexamples'])
        self.assertIn(digest(c),g['unresolved'])
        with self.assertRaises(ValueError):generalize([a,b,c],s|{'evidence_count':3})
        self.assertEqual(generalize([a],s)['state'],'UNKNOWN')
        with self.assertRaises(ValueError):generalize([a,interpret([event('2')],'other')],s|{'evidence_count':2})

    def test_binding_tamper_rejected(self):
        t=task('1');t['content_sha']='zz'
        with self.assertRaises(ValueError):observe(t,scope('1'))
        ob=observe(task('1'),scope('1'))
        ob['scope']['interval_ms']=[0,20000]
        with self.assertRaises(ValueError):verify(ob,ref())
        self.assertEqual(LEVELS,('ALGORITHM_OUTPUT','CANDIDATE_OBSERVATION','VERIFIED_EVENT','SONG_INTERPRETATION','CROSS_SONG_REGULARITY'))
        self.assertEqual(STATES,('SUPPORTED','CONFLICTING','COUNTEREXAMPLE','UNKNOWN','NOT_APPLICABLE'))

if __name__=='__main__':unittest.main()
